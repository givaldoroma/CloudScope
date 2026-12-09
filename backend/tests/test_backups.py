import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cloudscope.api import create_app
from cloudscope.backup_demo import ACCOUNT,demo_payloads,generate_backup_demo
from cloudscope.backups import backup_dashboard,export_inputs,import_backups,validate
from cloudscope.formats import DataError
from cloudscope.regional import publish,register_capture


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='cloudscope-backup-test-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.workspace=self.root/'store';self.store=self.root/'backups'

    def capture(self,change=None):
        meta,raw,inputs=demo_payloads()[0];rows=json.loads(raw)
        if change:change(meta,rows)
        raw=json.dumps(rows).encode();meta['sha256']=hashlib.sha256(raw).hexdigest()
        folder=self.root/'capture';folder.mkdir(exist_ok=True)
        (folder/'capture.json').write_text(json.dumps(meta));(folder/'resources.json').write_bytes(raw);(folder/'inputs.json').write_bytes(inputs)
        return folder

    def test_config_history_and_restore_evidence_are_separate(self):
        generate_backup_demo(self.workspace)
        view=backup_dashboard(self.store,page_size=100)
        self.assertEqual(view['summary'],dict(observed=6,evaluated_databases=4,automatic_enabled=2,with_active_backup=3,query_gaps=2,inherited_pdbs=1))
        self.assertFalse(view['metadata']['restore_tested']);self.assertIsNone(view['metadata']['rpo_target'])
        root=next(row for row in view['records'] if row['resource_id']=='demo-db-a')
        self.assertEqual(root['latest_backup_state'],'FAILED');self.assertIsNotNone(root['latest_active_ended'])
        self.assertNotIn('backups_json',root);self.assertNotIn('backups',root)
        detail=backup_dashboard(self.store,resource_id='demo-adb-auto')['records'][0]
        self.assertIsNone(detail['auto_backup_enabled']);self.assertTrue(detail['backups'][0]['is_restorable']);self.assertFalse(detail['restore_tested'])

    def test_pdb_inherits_reference_without_double_counting(self):
        generate_backup_demo(self.workspace)
        pdb=backup_dashboard(self.store,basis='inherited')['records'][0]
        self.assertEqual(pdb['parent_name'],'demo-db-a');self.assertIsNone(pdb['history_count'])
        self.assertEqual(backup_dashboard(self.store,basis='inherited')['summary']['automatic_enabled'],0)
        unknown=backup_dashboard(self.store,basis='parent_unknown')['records'][0]
        self.assertEqual(unknown['detail_status'],'failed');self.assertIsNone(unknown['latest_active_ended'])

    def test_incomplete_capture_retains_previous_and_date(self):
        folder=self.capture();import_backups(folder,self.store)
        before=(self.store/'manifest.json').read_bytes()
        folder=self.capture(lambda meta,rows:meta.update(capture_complete=False,collected_at='2026-01-13T00:00:00Z'))
        self.assertEqual(import_backups(folder,self.store)['status'],'retained_previous')
        self.assertEqual((self.store/'manifest.json').read_bytes(),before)
        self.assertEqual(backup_dashboard(self.store)['last_attempt']['status'],'failed')

    def test_altered_history_parent_or_secret_field_rejected(self):
        mutations=[lambda m,r:r[0].update(latest_backup_ended='2026-01-20T00:00:00Z'),
                   lambda m,r:r[2].update(recovery_window_days=999),
                   lambda m,r:r[0].update(wallet='SECRET'),lambda m,r:r[0].update(restore_tested=True),
                   lambda m,r:r[0].update(auto_backup_enabled='true')]
        for change in mutations:
            with self.subTest(change=change),self.assertRaises(DataError):validate(self.capture(change))

    def test_account_hash_duplicate_and_incomplete_history_rejected(self):
        with self.assertRaises(DataError):validate(self.capture(),expected_account='0'*64)
        with self.assertRaises(DataError):validate(self.capture(lambda m,r:r[0].update(history_count=0)))
        with self.assertRaises(DataError):validate(self.capture(lambda m,r:r[0].update(history_status='failed')))

    def test_missing_history_times_remain_unknown_even_with_active_state(self):
        def missing(meta,rows):
            history=json.loads(rows[0]['backups_json'])
            for item in history:item.update(time_started=None,time_ended=None)
            rows[0].update(backups_json=json.dumps(history),latest_backup_state=None,latest_backup_started=None,latest_backup_ended=None,latest_active_ended=None)
            rows[2]['latest_active_ended']=None
        folder=self.capture(missing)
        self.assertEqual(validate(folder)[1][0]['history_count'],2)
        def fake_latest(meta,rows):
            missing(meta,rows);rows[0]['latest_backup_state']='ACTIVE'
        with self.assertRaises(DataError):validate(self.capture(fake_latest))

    def test_empty_inventory_differs_from_region_without_snapshot(self):
        generate_backup_demo(self.workspace)
        self.assertEqual(backup_dashboard(self.store,region='eu-frankfurt-1')['summary']['observed'],0)
        missing=backup_dashboard(self.store,region='us-phoenix-1')
        self.assertIsNone(missing['summary']);self.assertIsNone(missing['pagination']['total'])
        self.assertEqual(missing['status'],'no_data')
        with self.assertRaises(DataError):export_inputs(self.workspace,'../../escape',self.root/'bad.json')

    def test_pagination_search_detail_and_policy_failure(self):
        generate_backup_demo(self.workspace)
        ids=[backup_dashboard(self.store,page=i,page_size=1)['records'][0]['resource_id'] for i in range(1,7)]
        self.assertEqual(len(set(ids)),6)
        self.assertEqual(backup_dashboard(self.store,q="' OR 1=1")['pagination']['total'],0)
        self.assertEqual(backup_dashboard(self.store,state='TERMINATED')['pagination']['total'],0)
        self.assertEqual(backup_dashboard(self.store,state='AVAILABLE')['pagination']['total'],6)
        row=backup_dashboard(self.store,resource_id='demo-db-policy')['records'][0]
        self.assertEqual(row['policy_status'],'failed');self.assertIsNone(row['policy_retention_days']);self.assertIsNotNone(row['latest_active_ended'])

    def test_api_only_reads_validates_and_does_not_cache(self):
        generate_backup_demo(self.workspace)
        with TestClient(create_app(self.workspace,self.root/'no-ui')) as client:
            response=client.get('/api/backups');self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers['cache-control'],'no-store')
            self.assertEqual(client.post('/api/backups').status_code,405)
            self.assertEqual(client.get('/api/backups?auto=maybe').status_code,422)
            self.assertEqual(client.get('/api/backups?page_size=101').status_code,422)
            self.assertEqual(client.get('/api/backups?resource_id=demo-db-a').json()['records'][0]['backups'][0]['state'],'FAILED')
