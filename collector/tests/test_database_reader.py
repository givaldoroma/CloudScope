import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from database_reader import collect_databases


class DatabaseReaderTests(unittest.TestCase):
    def reader(self, indexed_pdb=True, list_failure=False, get_failure=False, repeat=False, is_cdb=True, empty_children=False, home_failure=False):
        search_kind, database_kind = object(), object()
        self.calls=[]
        common={'compartment_id':'demo-compartment','lifecycle_state':'AVAILABLE','time_created':'2026-01-01T00:00:00Z'}
        cdb=NS(identifier='demo-cdb',resource_type='Database',display_name='Demo CDB',**common)
        pdb=NS(identifier='demo-pdb',resource_type='PluggableDatabase',display_name='Demo PDB',**common)
        child=NS(id='demo-pdb',pdb_name='DEMO_PDB',container_database_id='demo-cdb',**common)
        def search(details,**options):
            self.calls.append(('SearchResources',details['query']))
            return NS(data=NS(items=[cdb,pdb] if indexed_pdb else [cdb]),headers={})
        def get_database(identifier):
            self.calls.append(('GetDatabase',identifier))
            return NS(data=NS(id=identifier,db_name='DEMO_CDB',db_unique_name='DEMO_UNIQUE',is_cdb=is_cdb,
                db_home_id='demo-home',db_system_id='demo-system',vm_cluster_id=None,
                connection_strings={'secret':'DO_NOT_STORE_SECRET_VALUE'},admin_password='DO_NOT_STORE_SECRET_VALUE',**common))
        def get_home(identifier):
            self.calls.append(('GetDbHome',identifier))
            if home_failure:raise PermissionError('DO_NOT_STORE_SECRET_VALUE')
            return NS(data=NS(id=identifier,db_version='19.27.0.0'))
        def listing(**options):
            self.calls.append(('ListPluggableDatabases',options))
            if list_failure:
                raise PermissionError('DO_NOT_STORE_SECRET_VALUE')
            return NS(data=[] if empty_children else [child],headers={'opc-next-page':'repeated'} if repeat else {})
        def get_pdb(identifier):
            self.calls.append(('GetPluggableDatabase',identifier))
            if get_failure:
                error=Exception('DO_NOT_STORE_SECRET_VALUE');error.status=404;error.code='NotAuthorizedOrNotFound';raise error
            return NS(data=NS(id=identifier,pdb_name='DEMO_PDB',container_database_id='demo-cdb',open_mode='READ_WRITE',patch_version='19.27.0.0',**common))
        db=NS(get_database=get_database,get_db_home=get_home,list_pluggable_databases=listing,get_pluggable_database=get_pdb)
        return NS(home_region='sa-saopaulo-1',regions=[{'region':'sa-saopaulo-1','status':'READY'}],
            compartments=[{'id':'demo-compartment','name':'Demonstração'}],operations=[],account_hash='0'*64,
            discover=lambda:None,client=lambda kind,region:NS(search_resources=search) if kind is search_kind else db,
            oci=NS(__version__='ficticio',resource_search=NS(ResourceSearchClient=search_kind,models=NS(StructuredSearchDetails=lambda **x:x)),database=NS(DatabaseClient=database_kind)))

    def collect(self,directory,**options):
        result=collect_databases(self.reader(**options),Path(directory))
        folder=Path(result['capture'])
        return result,json.loads((folder/'capture.json').read_text()),json.loads((folder/'resources.json').read_text(encoding='utf-8'))

    def test_search_list_and_get_deduplicate_and_exclude_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory)
            self.assertEqual(result['rows'],2)
            pdb=next(row for row in rows if row['resource_type']=='PluggableDatabase')
            cdb=next(row for row in rows if row['resource_type']=='Database')
            self.assertEqual(pdb['discovery'],'search+pdb_list')
            self.assertEqual(pdb['parent_id'],cdb['resource_id'])
            self.assertEqual(cdb['db_version'],'19.27.0.0')
            self.assertEqual(cdb['pdb_count'],1)
            self.assertEqual(pdb['open_mode'],'READ_WRITE')
            self.assertFalse(meta['sql_used'])
            self.assertNotIn('DO_NOT_STORE_SECRET_VALUE',json.dumps(rows)+json.dumps(meta))
            self.assertEqual(sum(call[0]=='GetPluggableDatabase' for call in self.calls),1)

    def test_list_discovers_pdb_not_yet_in_search(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,indexed_pdb=False)
            self.assertEqual(len(meta['roots']),1)
            self.assertEqual(result['rows'],2)
            self.assertEqual(next(row for row in rows if row['resource_type']=='PluggableDatabase')['discovery'],'pdb_list')

    def test_non_cdb_skips_pdb_query_and_unknown_is_not_inferred_false(self):
        for flag in (False,None):
            with self.subTest(flag=flag),tempfile.TemporaryDirectory() as directory:
                result,meta,rows=self.collect(directory,indexed_pdb=False,is_cdb=flag,empty_children=True)
                row=rows[0]
                self.assertIs(row['is_cdb'],flag)
                self.assertEqual(row['pdb_list_status'],'not_applicable' if flag is False else 'passed')
                self.assertEqual(sum(call[0]=='ListPluggableDatabases' for call in self.calls),0 if flag is False else 1)

    def test_failed_get_retains_list_or_index_without_fake_open_mode(self):
        for empty in (False,True):
            with self.subTest(empty=empty),tempfile.TemporaryDirectory() as directory:
                result,meta,rows=self.collect(directory,get_failure=True,empty_children=empty)
                row=next(row for row in rows if row['resource_type']=='PluggableDatabase')
                self.assertEqual(row['detail_status'],'failed')
                self.assertIsNone(row['open_mode'])
                self.assertEqual(row['source'],'OCI_RESOURCE_SEARCH' if empty else 'OCI_PDB_LIST')
                self.assertEqual(row['parent_id'],None if empty else 'demo-cdb')
                self.assertEqual(result['status'],'captured')
                self.assertNotIn('DO_NOT_STORE_SECRET_VALUE',json.dumps(meta))

    def test_failed_or_repeated_pdb_pagination_does_not_claim_zero_children(self):
        for options in ({'list_failure':True},{'repeat':True}):
            with self.subTest(options=options),tempfile.TemporaryDirectory() as directory:
                result,meta,rows=self.collect(directory,**options)
                row=next(row for row in rows if row['resource_type']=='Database')
                self.assertIsNone(row['pdb_count'])
                self.assertEqual(row['pdb_list_status'],'failed')
                self.assertEqual(result['status'],'diagnostic_only')
                self.assertFalse(meta['discovery_complete'])

    def test_database_home_failure_keeps_primary_database_without_inventing_version(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,home_failure=True)
            row=next(row for row in rows if row['resource_type']=='Database')
            self.assertEqual(row['detail_status'],'passed')
            self.assertTrue(row['is_cdb'])
            self.assertIsNone(row['db_version'])
            self.assertEqual(row['home_status'],'failed')
            self.assertEqual(result['status'],'captured')

    def test_autonomous_types_keep_explicit_container_relationship_without_pdb_inference(self):
        reader=self.reader()
        original=reader.client
        common={'compartment_id':'demo-compartment','lifecycle_state':'AVAILABLE','time_created':'2026-01-01T00:00:00Z'}
        items=[NS(identifier='demo-adb',resource_type='AutonomousDatabase',display_name='Demo ADB',**common),
               NS(identifier='demo-acdb',resource_type='AutonomousContainerDatabase',display_name='Demo ACDB',**common)]
        def client(kind,region):
            value=original(kind,region)
            if hasattr(value,'search_resources'):
                return NS(search_resources=lambda *args,**kwargs:NS(data=NS(items=items),headers={}))
            value.get_autonomous_database=lambda identifier:NS(data=NS(id=identifier,display_name='Demo ADB',db_name='DEMO_ADB',db_version='23ai',autonomous_container_database_id='demo-acdb',**common))
            value.get_autonomous_container_database=lambda identifier:NS(data=NS(id=identifier,display_name='Demo ACDB',db_name='DEMO_ACDB',db_version='23ai',cloud_autonomous_vm_cluster_id='demo-cluster',**common))
            return value
        reader.client=client
        with tempfile.TemporaryDirectory() as directory:
            result=collect_databases(reader,Path(directory))
            rows=json.loads((Path(result['capture'])/'resources.json').read_text(encoding='utf-8'))
            adb=next(row for row in rows if row['resource_type']=='AutonomousDatabase')
            acdb=next(row for row in rows if row['resource_type']=='AutonomousContainerDatabase')
            self.assertIsNone(adb['is_cdb'])
            self.assertEqual(adb['parent_id'],acdb['resource_id'])
            self.assertTrue(acdb['is_cdb'])
            self.assertFalse(any(call[0]=='ListPluggableDatabases' for call in self.calls))
