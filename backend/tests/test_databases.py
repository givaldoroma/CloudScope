import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cloudscope.api import create_app
from cloudscope.database_demo import demo_payload
from cloudscope.databases import database_dashboard, import_databases
from cloudscope.formats import DataError


class DatabaseInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='cloudscope-databases-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store, self.capture = self.root/'databases', self.root/'capture'
        self.capture.mkdir()
        self.meta, self.raw = demo_payload()

    def write(self, rows=None, **updates):
        meta = json.loads(json.dumps({**self.meta, **updates}))
        raw = self.raw if rows is None else json.dumps(rows).encode()
        meta.update(rows=len(json.loads(raw)), sha256=hashlib.sha256(raw).hexdigest())
        (self.capture/'capture.json').write_text(json.dumps(meta), encoding='utf-8')
        (self.capture/'resources.json').write_bytes(raw)
        return self.capture

    def test_counts_classification_parent_links_and_unknown_are_preserved(self):
        import_databases(self.write(),self.store)
        view=database_dashboard(self.store)
        self.assertEqual(view['summary'],{'observed':10,'verified':9,'databases':7,'cdbs':3,'pdbs':3,'classification_unknown':1,'pdbs_verified':3})
        self.assertFalse(view['metadata']['sql_used'])
        self.assertEqual(database_dashboard(self.store,classification='NON_CDB')['summary']['observed'],1)
        self.assertEqual(database_dashboard(self.store,classification='UNKNOWN')['records'][0]['is_cdb'],None)
        cdb=database_dashboard(self.store,container='demo-cdb-a')
        self.assertEqual(cdb['summary']['observed'],3)
        self.assertEqual(cdb['summary']['pdbs'],2)
        pdbs=database_dashboard(self.store,container='demo-cdb-a',classification='PDB')
        self.assertTrue(all(row['parent_name']=='demo-cdb-a' for row in pdbs['records']))

    def test_autonomous_is_not_inferred_to_be_non_cdb_or_another_pdb(self):
        import_databases(self.write(),self.store)
        view=database_dashboard(self.store,classification='AUTONOMOUS')
        self.assertEqual(view['summary']['observed'],2)
        self.assertTrue(all(row['is_cdb'] is None for row in view['records']))
        self.assertEqual(database_dashboard(self.store,container='demo-acdb')['summary']['observed'],2)

    def test_reimport_no_duplicates_revision_no_summing_and_old_parquet_immutable(self):
        import_databases(self.write(),self.store)
        before=(self.store/'manifest.json').read_bytes()
        old=json.loads(before)['current']['parquet']
        content=(self.store/old).read_bytes()
        self.assertEqual(import_databases(self.capture,self.store)['status'],'already_imported')
        self.assertEqual((self.store/'manifest.json').read_bytes(),before)
        rows=json.loads(self.raw);rows[0]['state']='UPDATING'
        import_databases(self.write(rows,collected_at='2026-01-13T00:00:00Z'),self.store)
        self.assertEqual(database_dashboard(self.store)['summary']['observed'],10)
        self.assertEqual((self.store/old).read_bytes(),content)

    def test_failed_search_retains_snapshot_and_first_failure_is_not_zero(self):
        import_databases(self.write(),self.store)
        before=(self.store/'manifest.json').read_bytes()
        ops=[{'operation':'SearchResources','region':region,'status':'failed','http_status':403,'code':'NotAuthorized'} for region in self.meta['selected_regions']]
        capture=self.write([],collected_at='2026-01-13T00:00:00Z',roots=[],child_lists=[],operations=ops,discovery_complete=False)
        self.assertFalse(import_databases(capture,self.store)['published'])
        self.assertEqual((self.store/'manifest.json').read_bytes(),before)
        self.assertEqual(database_dashboard(self.store)['last_attempt']['status'],'failed')
        self.assertFalse(import_databases(capture,self.root/'empty')['published'])
        self.assertIsNone(database_dashboard(self.root/'empty')['summary'])

    def test_failed_child_pagination_does_not_erase_previous_pdbs(self):
        import_databases(self.write(),self.store)
        rows=json.loads(self.raw);meta=json.loads(json.dumps(self.meta))
        for row in rows:
            if row['resource_id']=='demo-cdb-a':row.update(pdb_list_status='failed',pdb_count=None)
            if row['parent_id']=='demo-cdb-a':row.update(discovery='search',listed_in_parent=None)
        for group in meta['child_lists']:
            if group['parent_id']=='demo-cdb-a':group.update(status='failed',ids=[])
        for op in meta['operations']:
            if op['operation']=='ListPluggableDatabases' and op['resource_id']=='demo-cdb-a':op.update(status='failed',returned=0,code='NotAuthorized')
        result=import_databases(self.write(rows,collected_at='2026-01-13T00:00:00Z',child_lists=meta['child_lists'],operations=meta['operations'],discovery_complete=False),self.store)
        self.assertFalse(result['published'])
        self.assertEqual(database_dashboard(self.store)['summary']['pdbs'],3)

    def test_credentials_sql_capture_wrong_account_and_tampering_are_rejected(self):
        with self.assertRaisesRegex(DataError,'outra conta'):
            import_databases(self.write(),self.store,expected_account='0'*64)
        with self.assertRaisesRegex(DataError,'sem SQL'):
            import_databases(self.write(sql_used=True),self.store)
        rows=json.loads(self.raw);rows[0]['connection_strings']='FAKE_PASSWORD'
        with self.assertRaisesRegex(DataError,'Campos inesperados'):
            import_databases(self.write(rows),self.store)
        self.write();(self.capture/'resources.json').write_bytes(b'[]')
        with self.assertRaisesRegex(DataError,'Hash'):
            import_databases(self.capture,self.store)
        self.assertFalse((self.store/'manifest.json').exists())

    def test_ambiguous_parent_unproven_version_and_fake_boolean_are_rejected(self):
        rows=json.loads(self.raw);rows[0]['is_cdb']='false'
        with self.assertRaisesRegex(DataError,'Metadado'):
            import_databases(self.write(rows),self.store)
        rows=json.loads(self.raw);rows[0]['home_status']='failed'
        with self.assertRaisesRegex(DataError,'Versão'):
            import_databases(self.write(rows),self.store)
        rows=json.loads(self.raw);rows[4]['parent_id']='demo-cdb-b'
        with self.assertRaisesRegex(DataError,'Filho PDB'):
            import_databases(self.write(rows),self.store)

    def test_api_filters_literal_search_pagination_and_read_only(self):
        import_databases(self.write(),self.store)
        client=TestClient(create_app(self.root/'costs',self.root/'no-frontend'))
        self.addCleanup(client.close)
        body=client.get('/api/databases',params={'classification':'CDB'}).json()
        self.assertEqual(body['summary']['cdbs'],3)
        self.assertEqual(body['summary']['pdbs'],0)
        self.assertEqual(client.get('/api/databases',params={'q':"' OR 1=1"}).json()['summary']['observed'],0)
        ids=set()
        for page in range(1,6):
            data=client.get('/api/databases',params={'page':page,'page_size':2}).json()
            ids.update(row['resource_id'] for row in data['records'])
        self.assertEqual(len(ids),10)
        self.assertEqual(client.post('/api/databases').status_code,405)
        self.assertEqual(client.get('/api/databases',params={'classification':'SYSDBA'}).status_code,422)
        self.assertEqual(client.get('/api/databases',params={'page':0}).status_code,422)
        self.assertEqual(client.get('/api/databases').headers['cache-control'],'no-store')

    def test_stale_capture_and_cross_account_workspace_are_not_shown(self):
        import_databases(self.write(),self.store)
        with self.assertRaisesRegex(DataError,'anterior'):
            import_databases(self.write(collected_at='2026-01-11T00:00:00Z'),self.store)
        with self.assertRaisesRegex(DataError,'contas diferentes'):
            database_dashboard(self.store,expected_account='0'*64)
        cost=self.root/'costs';cost.mkdir()
        (cost/'manifest.json').write_text(json.dumps({'account_hash':'0'*64}),encoding='utf-8')
        client=TestClient(create_app(cost,self.root/'no-frontend'));self.addCleanup(client.close)
        self.assertEqual(client.get('/api/databases').status_code,422)

    def test_successful_empty_discovery_and_missing_snapshot_are_distinct(self):
        self.assertEqual(database_dashboard(self.store)['status'],'no_data')
        self.assertIsNone(database_dashboard(self.store)['summary'])
        ops=[{'operation':'SearchResources','region':region,'status':'passed','returned':0} for region in self.meta['selected_regions']]
        import_databases(self.write([],roots=[],child_lists=[],operations=ops),self.store)
        self.assertEqual(database_dashboard(self.store)['status'],'empty_index')
        self.assertFalse(database_dashboard(self.store)['metadata']['complete_tenancy'])

    def test_interrupted_publication_preserves_old_snapshot(self):
        import_databases(self.write(),self.store)
        before=(self.store/'manifest.json').read_bytes()
        import os
        original=os.replace
        def fail(source,target):
            if Path(target).name=='manifest.json':raise OSError('falha simulada')
            return original(source,target)
        with patch('cloudscope.databases.os.replace',side_effect=fail),self.assertRaises(OSError):
            import_databases(self.write(collected_at='2026-01-13T00:00:00Z'),self.store)
        self.assertEqual((self.store/'manifest.json').read_bytes(),before)
        self.assertEqual(database_dashboard(self.store)['last_attempt']['status'],'pending')
