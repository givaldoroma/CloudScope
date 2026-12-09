import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloudscope.formats import DataError
from cloudscope.inventory import COLUMNS, import_inventory, inventory_dashboard
from cloudscope.inventory_demo import generate_inventory_demo
from cloudscope.database_demo import generate_database_demo
from cloudscope.databases import database_dashboard
from cloudscope.regional import prepare,publish,record_attempt,register_capture


class RegionalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='cloudscope-regional-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.workspace=self.root/'store';self.core=self.root/'inventory';self.banks=self.root/'databases'
        generate_inventory_demo(self.core);generate_database_demo(self.banks)
        self.before=json.loads((self.core/'manifest.json').read_text())
        self.original=self.core/self.before['current']['parquet'];self.original_bytes=self.original.read_bytes()
        self.plan={'version':1,'account_hash':hashlib.sha256(b'demo-tenancy-ficticia').hexdigest(),'kind':'synthetic',
                   'regions':['sa-saopaulo-1','us-ashburn-1','eu-frankfurt-1','us-phoenix-1'],'modules':['inventory','databases']}

    def capture(self,region='eu-frankfurt-1',empty=False):
        rows=[]
        if not empty:
            sample=inventory_dashboard(self.core,page_size=100)['records'][0]
            sample={key:sample[key] for key in COLUMNS}
            sample.update(resource_id='demo-eu-instance',region=region,resource_type='Instance',shape='VM.Standard.E4.Flex',ocpus='2',memory_gbs='16',size_gbs=None,detail_status='passed',source='OCI_COMPUTE')
            rows=[sample]
        raw=json.dumps(rows).encode();folder=self.root/('capture-'+region);folder.mkdir(exist_ok=True)
        ops=[{'operation':'SearchResources','region':region,'status':'passed','returned':len(rows)}]
        ops += [{'operation':'GetInstance','region':region,'status':'passed','resource_id':row['resource_id']} for row in rows]
        meta={'version':1,'source_type':'OCI_INVENTORY','data_kind':'synthetic','account_hash':self.plan['account_hash'],
              'selected_regions':[region],'collected_at':'2026-01-13T00:00:00Z','search_complete':True,'rows':len(rows),
              'data_file':'resources.json','sha256':hashlib.sha256(raw).hexdigest(),'operations':ops}
        (folder/'capture.json').write_text(json.dumps(meta),encoding='utf-8');(folder/'resources.json').write_bytes(raw)
        return folder

    def test_migration_preserves_all_records_old_parquet_and_account(self):
        result=prepare(self.workspace,self.plan)
        self.assertEqual(inventory_dashboard(self.core)['summary']['observed'],8)
        self.assertEqual(database_dashboard(self.banks)['summary']['observed'],10)
        self.assertEqual(self.original.read_bytes(),self.original_bytes)
        self.assertTrue(list((self.core/'history').glob('legacy-*.json')))
        self.assertEqual(len(result['modules']['inventory']['available_regions']),2)
        self.assertTrue(json.loads((self.core/'manifest.json').read_text())['regional_mode'])
        self.assertEqual(json.loads((self.core/'manifest.json').read_text())['profile'],'oci-inventory-regional-v1')

    def test_next_region_adds_without_erasing_previous_and_dates_are_per_region(self):
        prepare(self.workspace,self.plan)
        register_capture(self.workspace,'inventory',self.capture())
        publish(self.core)
        view=inventory_dashboard(self.core,page_size=100)
        self.assertEqual(view['summary']['observed'],9)
        self.assertEqual({row['region'] for row in view['records']},{'sa-saopaulo-1','us-ashburn-1','eu-frankfurt-1'})
        self.assertTrue(all(row['observed_at'].startswith('2026-01-13') for row in view['records'] if row['region']=='eu-frankfurt-1'))
        self.assertTrue(all(row['observed_at'].startswith('2026-01-12') for row in view['records'] if row['region']=='sa-saopaulo-1'))

    def test_denied_region_without_snapshot_is_unknown_not_zero(self):
        prepare(self.workspace,self.plan)
        record_attempt(self.workspace,'inventory','us-phoenix-1',error={'code':'NotAuthorized','http_status':403})
        publish(self.core)
        view=inventory_dashboard(self.core,region='us-phoenix-1')
        self.assertEqual(view['status'],'failed');self.assertIsNone(view['summary']);self.assertIsNone(view['pagination']['total'])
        entry=next(row for row in view['metadata']['regional_coverage'] if row['region']=='us-phoenix-1')
        self.assertEqual(entry['status'],'denied');self.assertIsNone(entry['rows'])
        self.assertEqual(inventory_dashboard(self.core)['summary']['observed'],8)

    def test_failed_update_retains_region_snapshot_and_original_date(self):
        prepare(self.workspace,self.plan)
        register_capture(self.workspace,'inventory',self.capture());publish(self.core)
        record_attempt(self.workspace,'inventory','eu-frankfurt-1',error={'http_status':403,'code':'NotAuthorized'})
        publish(self.core)
        view=inventory_dashboard(self.core,region='eu-frankfurt-1')
        self.assertEqual(view['summary']['observed'],1)
        entry=next(row for row in view['metadata']['regional_coverage'] if row['region']=='eu-frankfurt-1')
        self.assertEqual(entry['status'],'retained');self.assertTrue(entry['last_attempt_denied'])
        self.assertTrue(entry['collected_at'].startswith('2026-01-13'))

    def test_empty_and_not_queried_are_distinct_in_api_contract(self):
        prepare(self.workspace,self.plan)
        register_capture(self.workspace,'inventory',self.capture(empty=True));publish(self.core)
        empty=inventory_dashboard(self.core,region='eu-frankfurt-1')
        absent=inventory_dashboard(self.core,region='us-phoenix-1')
        self.assertEqual(empty['status'],'empty_index');self.assertEqual(empty['summary']['observed'],0)
        self.assertEqual(absent['status'],'no_data');self.assertIsNone(absent['summary'])

    def test_legacy_whole_store_import_cannot_overwrite_regional_catalog(self):
        prepare(self.workspace,self.plan)
        before=(self.core/'manifest.json').read_bytes()
        with self.assertRaisesRegex(DataError,'regional consolidada'):
            import_inventory(self.capture(),self.core)
        self.assertEqual((self.core/'manifest.json').read_bytes(),before)

    def test_cross_account_and_wrong_region_leaf_are_rejected(self):
        with self.assertRaisesRegex(DataError,'outra conta'):
            prepare(self.workspace,{**self.plan,'account_hash':'0'*64})
        prepare(self.workspace,self.plan)
        register_capture(self.workspace,'inventory',self.capture())
        leaf=self.core/'regions/eu-frankfurt-1/manifest.json'
        data=json.loads(leaf.read_text());data['current']['regions']=['us-phoenix-1'];leaf.write_text(json.dumps(data))
        before=(self.core/'manifest.json').read_bytes()
        with self.assertRaisesRegex(DataError,'Folha regional'):
            publish(self.core)
        self.assertEqual((self.core/'manifest.json').read_bytes(),before)

    def test_failed_publication_keeps_previous_aggregate(self):
        prepare(self.workspace,self.plan)
        register_capture(self.workspace,'inventory',self.capture())
        before=(self.core/'manifest.json').read_bytes()
        import os
        original=os.replace
        def fail(source,target):
            if Path(target)==self.core/'manifest.json':raise OSError('falha simulada')
            return original(source,target)
        with patch('cloudscope.regional.os.replace',side_effect=fail),self.assertRaises(OSError):
            publish(self.core)
        self.assertEqual((self.core/'manifest.json').read_bytes(),before)

    def test_publishing_twice_reuses_data_without_duplicating_records(self):
        prepare(self.workspace,self.plan);publish(self.core)
        count=len(json.loads((self.core/'manifest.json').read_text())['snapshots'])
        publish(self.core)
        self.assertEqual(len(json.loads((self.core/'manifest.json').read_text())['snapshots']),count)
        self.assertEqual(inventory_dashboard(self.core)['summary']['observed'],8)
