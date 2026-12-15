import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from backup_reader import collect_backups


class BackupReaderTests(unittest.TestCase):
    def reader(self,mode='normal',policy=False):
        db_kind,recovery_kind=object(),object();self.calls=[]
        def get(identifier):
            self.calls.append(('GetDatabase',identifier))
            if mode=='auth':
                error=Exception('SECRET');error.status=401;raise error
            destination=NS(type='DBRS',dbrs_policy_id='demo-policy' if policy else None,is_retention_lock_enabled=True,vpc_password='SECRET',tde_wallet_backup_destination='SECRET')
            return NS(data=NS(id=identifier,db_backup_config=NS(auto_backup_enabled=False,recovery_window_in_days=30,backup_destination_details=[destination]),connection_strings={'password':'SECRET'}))
        def listing(**kwargs):
            self.calls.append(('ListBackups',kwargs))
            if mode=='denied':
                error=Exception('SECRET');error.status=403;error.code='NotAuthorized';raise error
            second='page' in kwargs
            item=NS(id='demo-backup-2' if second else 'demo-backup-1',database_id='other' if mode=='owner' else 'demo-db',display_name='Ficticio',type='FULL',
                    lifecycle_state='ACTIVE' if second else 'FAILED',time_started=None if mode=='missing_time' else '2026-01-01T01:00:00Z' if second else '2026-01-02T01:00:00Z',
                    time_ended=None if mode=='missing_time' else '2026-01-01T01:30:00Z' if second else '2026-01-02T01:01:00Z',password='SECRET')
            return NS(data=[item],headers={'opc-next-page':'again'} if mode=='repeat' or not second else {})
        def protection(identifier):
            self.calls.append(('GetProtectionPolicy',identifier));raise PermissionError('SECRET')
        db=NS(get_database=get,list_backups=listing)
        return NS(account_hash='0'*64,client=lambda kind,region:db if kind is db_kind else NS(get_protection_policy=protection),
                  oci=NS(database=NS(DatabaseClient=db_kind),recovery=NS(DatabaseRecoveryClient=recovery_kind)))

    def inputs(self):
        common=dict(region='sa-saopaulo-1',compartment_id='demo-compartment',compartment_name='Ficticio',state='AVAILABLE',detail_status='passed')
        return dict(version=1,account_hash='0'*64,region='sa-saopaulo-1',kind='partial',source_status='passed',inventory_collected_at='2026-01-01T00:00:00Z',inventory_capture_hash='demo',records=[
            dict(resource_id='demo-db',resource_type='Database',display_name='Ficticio DB',parent_id=None,**common),
            dict(resource_id='demo-pdb',resource_type='PluggableDatabase',display_name='Ficticio PDB',parent_id='demo-db',**common)])

    def collect(self,directory,**kwargs):
        result=collect_backups(self.reader(**kwargs),Path(directory),self.inputs(),'sa-saopaulo-1');folder=Path(result['capture'])
        return result,json.loads((folder/'capture.json').read_text()),json.loads((folder/'resources.json').read_text())

    def test_full_pagination_latest_failure_and_no_secrets_or_pdb_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory)
            self.assertEqual(result['status'],'captured');self.assertEqual(rows[0]['history_count'],2)
            self.assertEqual(rows[0]['latest_backup_state'],'FAILED');self.assertIsNotNone(rows[0]['latest_active_ended'])
            self.assertIs(rows[0]['auto_backup_enabled'],False);self.assertIsNone(rows[1]['history_count'])
            self.assertEqual(rows[1]['evaluation_basis'],'inherited');self.assertFalse(rows[0]['restore_tested'])
            self.assertEqual([call[0] for call in self.calls],['GetDatabase','ListBackups','ListBackups'])
            self.assertNotIn('SECRET',json.dumps(meta)+json.dumps(rows))

    def test_denial_repeat_and_wrong_owner_do_not_produce_zero_or_latest(self):
        for mode in ('denied','repeat','owner'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as directory:
                result,meta,rows=self.collect(directory,mode=mode)
                self.assertFalse(meta['capture_complete']);self.assertIsNone(rows[0]['history_count']);self.assertIsNone(rows[0]['latest_active_ended'])
                self.assertIsNone(rows[0]['backups_json']);self.assertNotIn('SECRET',json.dumps(meta))

    def test_optional_policy_denial_keeps_history_but_not_retention(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,policy=True)
            self.assertTrue(meta['capture_complete']);self.assertEqual(rows[0]['policy_status'],'failed')
            self.assertIsNone(rows[0]['policy_retention_days']);self.assertEqual(rows[0]['history_count'],2)

    def test_missing_timestamps_do_not_invent_latest_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            result,meta,rows=self.collect(directory,mode='missing_time')
            self.assertTrue(meta['capture_complete']);self.assertEqual(rows[0]['history_count'],2)
            self.assertIsNone(rows[0]['latest_backup_state']);self.assertIsNone(rows[0]['latest_active_ended'])

    def test_auth_error_stops_instead_of_writing_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(Exception):self.collect(directory,mode='auth')
            self.assertEqual(list(Path(directory).rglob('capture.json')),[])

    def test_other_account_rejected_before_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            reader=self.reader();inputs=self.inputs();inputs['account_hash']='1'*64
            with self.assertRaises(ValueError):collect_backups(reader,Path(directory),inputs,'sa-saopaulo-1')
            self.assertEqual(self.calls,[])

    def test_autonomous_nullable_flags_and_container_context(self):
        inputs=self.inputs();inputs['records']=inputs['records'][:1]
        inputs['records'][0]['resource_type']='AutonomousDatabase'
        def adb(identifier):
            return NS(data=NS(id=identifier,backup_config=None,backup_retention_period_in_days=45,
                             long_term_backup_schedule=NS(retention_period_in_days=365,is_disabled=False),is_backup_retention_locked=None))
        def listing(**kwargs):
            self.assertEqual(kwargs['autonomous_database_id'],'demo-db')
            return NS(data=[NS(id='demo-adb-backup',autonomous_database_id='demo-db',display_name='Ficticio',type='FULL',lifecycle_state='ACTIVE',
                              time_started='2026-01-01T00:00:00Z',time_ended='2026-01-01T01:00:00Z',is_restorable=True,is_automatic=True)],headers={})
        reader=self.reader();reader.client=lambda kind,region:NS(get_autonomous_database=adb,list_autonomous_database_backups=listing)
        with tempfile.TemporaryDirectory() as directory:
            result=collect_backups(reader,Path(directory),inputs,'sa-saopaulo-1')
            row=json.loads((Path(result['capture'])/'resources.json').read_text())[0]
            self.assertIsNone(row['auto_backup_enabled']);self.assertEqual(row['adb_retention_days'],45)
            self.assertEqual(row['long_term_retention_days'],365);self.assertFalse(row['restore_tested'])
        inputs['records'][0]['resource_type']='AutonomousContainerDatabase'
        reader.client=lambda kind,region:NS(get_autonomous_container_database=lambda identifier:NS(data=NS(id=identifier,backup_config=NS(recovery_window_in_days=30))))
        with tempfile.TemporaryDirectory() as directory:
            result=collect_backups(reader,Path(directory),inputs,'sa-saopaulo-1')
            row=json.loads((Path(result['capture'])/'resources.json').read_text())[0]
            self.assertEqual(row['evaluation_basis'],'container_context');self.assertEqual(row['history_status'],'not_applicable')
            self.assertIsNone(row['history_count']);self.assertEqual(row['recovery_window_days'],30)
