"""Proteção fictícia: configuração não equivale a histórico nem teste de restauração."""

import hashlib
import json
import tempfile
from pathlib import Path

from .backup_contract import COLUMNS
from .regional import prepare,register_capture,publish

ACCOUNT=hashlib.sha256(b'demo-tenancy-ficticia').hexdigest()


def demo_payloads():
    records=[];references=[];ops=[]
    definitions=[('db-a','Database',None),('db-off','Database',None),('db-policy','Database',None),
                 ('adb-auto','AutonomousDatabase',None),('pdb-a','PluggableDatabase','db-a'),('pdb-unknown','PluggableDatabase',None)]
    for name,kind,parent in definitions:
        region='us-ashburn-1' if name in ('db-policy','adb-auto') else 'sa-saopaulo-1'
        row={key:None for key in COLUMNS}
        row.update(resource_id='demo-'+name,resource_type=kind,display_name='demo-'+name,region=region,compartment_id='demo-compartment-0',compartment_name='demo-laboratorio',
                   parent_id='demo-'+parent if parent else None,inventory_state='AVAILABLE',inventory_detail_status='failed' if name=='pdb-unknown' else 'passed',
                   inventory_observed_at='2026-01-12T00:00:00Z',evaluation_basis='parent_unknown' if kind=='PluggableDatabase' else 'direct',
                   destination_types='[]',config_status='parent_unknown' if kind=='PluggableDatabase' else 'passed',history_status='parent_unknown' if kind=='PluggableDatabase' else 'passed',
                   policy_status='not_reported',detail_status='failed' if name=='pdb-unknown' else 'passed',source='OCI_DATABASE_INVENTORY' if kind=='PluggableDatabase' else 'OCI_DATABASE_BACKUP_APIS',restore_tested=False)
        references.append({key:row[key] for key in ('resource_id','resource_type','display_name','region','compartment_id','compartment_name','parent_id') }|
                          {'state':'AVAILABLE','detail_status':row['inventory_detail_status']})
        if kind!='PluggableDatabase':
            row.update(auto_backup_enabled=None if kind=='AutonomousDatabase' else name!='db-off',recovery_window_days=30 if kind=='Database' and name!='db-off' else None,
                       adb_retention_days=45 if kind=='AutonomousDatabase' else None,long_term_retention_days=365 if kind=='AutonomousDatabase' else None)
            history=[]
            if name!='db-off':
                history.append({'backup_id':'demo-backup-'+name,'database_id':row['resource_id'],'display_name':'demo-backup-'+name,'backup_type':'FULL','state':'ACTIVE',
                     'time_started':'2026-01-11T01:00:00+00:00','time_ended':'2026-01-11T01:30:00+00:00','retention_days':30,'available_until':None,
                     'is_automatic':True if kind=='AutonomousDatabase' else None,'is_restorable':True if kind=='AutonomousDatabase' else None})
            if name=='db-a':
                history.insert(0,{**history[0],'backup_id':'demo-failed-db-a','state':'FAILED','time_started':'2026-01-12T01:00:00+00:00','time_ended':'2026-01-12T01:01:00+00:00'})
            row.update(backups_json=json.dumps(history),history_count=len(history),failed_backup_count=sum(item['state']=='FAILED' for item in history),
                       latest_backup_state=history[0]['state'] if history else None,latest_backup_started=history[0]['time_started'] if history else None,
                       latest_backup_ended=history[0]['time_ended'] if history else None,latest_active_ended=max((item['time_ended'] for item in history if item['state']=='ACTIVE'),default=None))
            getter='GetDatabase' if kind=='Database' else 'GetAutonomousDatabase'
            listing='ListBackups' if kind=='Database' else 'ListAutonomousDatabaseBackups'
            ops.extend([{'operation':getter,'region':region,'resource_id':row['resource_id'],'status':'passed'},
                        {'operation':listing,'region':region,'resource_id':row['resource_id'],'status':'passed','returned':len(history)}])
            if name=='db-policy':
                row.update(policy_id='demo-protection-policy',policy_status='failed')
                ops.append({'operation':'GetProtectionPolicy','region':region,'resource_id':row['policy_id'],'status':'failed','http_status':403,'code':'NotAuthorized'})
        records.append(row)
    parent=records[0];child=records[4]
    for key in ('auto_backup_enabled','recovery_window_days','adb_retention_days','long_term_retention_days','long_term_disabled','destination_types','policy_id','policy_retention_days','retention_lock','latest_active_ended'):
        child[key]=parent[key]
    child.update(evaluation_basis='inherited',config_status='inherited',history_status='inherited',policy_status='inherited',source='PARENT_DATABASE_METADATA')
    payloads=[]
    for region in ('sa-saopaulo-1','us-ashburn-1','eu-frankfurt-1'):
        selected=[row for row in records if row['region']==region];refs=[row for row in references if row['region']==region]
        raw=json.dumps(selected).encode();inputs={'version':1,'account_hash':ACCOUNT,'kind':'synthetic','region':region,'source_status':'passed',
            'inventory_collected_at':'2026-01-12T00:00:00Z','inventory_capture_hash':'demo-inventory','records':refs}
        input_raw=json.dumps(inputs).encode()
        meta={'version':1,'source_type':'OCI_BACKUP_INVENTORY','data_kind':'synthetic','account_hash':ACCOUNT,'selected_regions':[region],
              'collected_at':'2026-01-12T02:00:00Z','capture_complete':True,'sql_used':False,'restore_performed':False,'rows':len(selected),
              'data_file':'resources.json','sha256':hashlib.sha256(raw).hexdigest(),'inventory_sha256':hashlib.sha256(input_raw).hexdigest(),
              'operations':[{'operation':'ReadDatabaseInventory','region':region,'status':'passed','returned':len(refs)}]+[op for op in ops if op['region']==region]}
        payloads.append((meta,raw,input_raw))
    return payloads


def generate_backup_demo(workspace):
    plan={'version':1,'account_hash':ACCOUNT,'kind':'synthetic','regions':['sa-saopaulo-1','us-ashburn-1','eu-frankfurt-1','us-phoenix-1'],'modules':['backups']}
    prepare(workspace,plan)
    for meta,raw,inputs in demo_payloads():
        with tempfile.TemporaryDirectory(prefix='cloudscope-backup-demo-') as directory:
            folder=Path(directory)
            (folder/'capture.json').write_text(json.dumps(meta),encoding='utf-8');(folder/'resources.json').write_bytes(raw);(folder/'inputs.json').write_bytes(inputs)
            register_capture(workspace,'backups',folder)
    result=publish(workspace.parent/'backups')
    return {'status':'demo_ready','rows':result['rows'],'kind':'synthetic'}
