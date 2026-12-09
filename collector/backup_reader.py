"""Consulta configuração e histórico disponíveis, sem criar backups ou restaurar."""

import hashlib
import json
import uuid
from datetime import datetime,timezone
from pathlib import Path

from oci_reader import safe_error,utc_now

ROOT=Path(__file__).resolve().parents[1]
GETS={'Database':'GetDatabase','AutonomousDatabase':'GetAutonomousDatabase','AutonomousContainerDatabase':'GetAutonomousContainerDatabase'}


def text_time(value):
    if value is None:return None
    parsed=value if isinstance(value,datetime) else datetime.fromisoformat(str(value).replace('Z','+00:00'))
    if parsed.tzinfo is None:raise ValueError('Data de backup sem fuso.')
    return parsed.astimezone(timezone.utc).isoformat()


def collect_backups(reader,output,inputs,region):
    target=output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT/'data'):
        raise ValueError('Proteção real deve ficar em data/, fora dos diretórios públicos.')
    if inputs['account_hash']!=reader.account_hash or inputs['region']!=region or inputs.get('source_status')!='passed':
        raise ValueError('Inventário de origem indisponível ou de outra conta/região.')
    source_rows=inputs['records']
    if len(source_rows)>1000:
        raise ValueError('Limite de mil entidades por captura excedido.')
    folder=target/uuid.uuid4().hex;folder.mkdir(parents=True)
    client=reader.client(reader.oci.database.DatabaseClient,region)
    records=[];operations=[{'operation':'ReadDatabaseInventory','region':region,'status':'passed','returned':len(source_rows)}]
    complete=True;policy_cache={};total_history=0
    for item in source_rows:
        row={key:None for key in ('auto_backup_enabled','recovery_window_days','adb_retention_days','long_term_retention_days','long_term_disabled',
            'backup_window','full_backup_window','full_backup_day','policy_id','policy_name','policy_state','policy_retention_days','retention_lock',
            'history_count','latest_backup_state','latest_backup_started','latest_backup_ended','latest_active_ended','failed_backup_count',
            'service_last_backup_at','service_last_failed_at','backups_json')}
        row.update({key:item.get(key) for key in ('resource_id','resource_type','display_name','region','compartment_id','compartment_name','parent_id')})
        row.update(inventory_state=item.get('state'),inventory_detail_status=item['detail_status'],inventory_observed_at=inputs['inventory_collected_at'],
            evaluation_basis='direct',destination_types='[]',policy_status='not_reported',config_status='failed',history_status='failed',
            detail_status='failed',source='OCI_DATABASE_BACKUP_APIS',restore_tested=False)
        kind,identifier=item['resource_type'],item['resource_id']
        if kind=='PluggableDatabase':
            row.update(evaluation_basis='parent_unknown',config_status='parent_unknown',history_status='parent_unknown',source='OCI_DATABASE_INVENTORY')
            records.append(row);continue
        try:
            getter=getattr(client,{'Database':'get_database','AutonomousDatabase':'get_autonomous_database','AutonomousContainerDatabase':'get_autonomous_container_database'}[kind])
            detail=getter(identifier).data
            if detail.id!=identifier:raise ValueError('Configuração retornou outro banco.')
            operations.append({'operation':GETS[kind],'region':region,'resource_id':identifier,'status':'passed'})
            cfg=getattr(detail,'db_backup_config',None) if kind=='Database' else getattr(detail,'backup_config',None)
            destinations=getattr(cfg,'backup_destination_details',None) or []
            types=sorted({d.type for d in destinations if d.type})
            policy_ids=sorted({d.dbrs_policy_id for d in destinations if getattr(d,'dbrs_policy_id',None)})
            if len(policy_ids)>1:raise ValueError('Mais de uma política DBRS exige tratamento específico.')
            row.update(config_status='passed',destination_types=json.dumps(types),
                auto_backup_enabled=getattr(cfg,'auto_backup_enabled',None),
                recovery_window_days=getattr(cfg,'recovery_window_in_days',None),
                backup_window=getattr(cfg,'auto_backup_window',None),full_backup_window=getattr(cfg,'auto_full_backup_window',None),
                full_backup_day=getattr(cfg,'auto_full_backup_day',None),
                service_last_backup_at=text_time(getattr(detail,'last_backup_timestamp',None) or getattr(detail,'time_of_last_backup',None)),
                service_last_failed_at=text_time(getattr(detail,'last_failed_backup_timestamp',None)))
            locks={d.is_retention_lock_enabled for d in destinations if getattr(d,'is_retention_lock_enabled',None) is not None}
            row['retention_lock']=next(iter(locks)) if len(locks)==1 else None
            if kind=='AutonomousDatabase':
                schedule=getattr(detail,'long_term_backup_schedule',None)
                row.update(adb_retention_days=getattr(detail,'backup_retention_period_in_days',None),
                    long_term_retention_days=getattr(schedule,'retention_period_in_days',None),long_term_disabled=getattr(schedule,'is_disabled',None),
                    retention_lock=getattr(detail,'is_backup_retention_locked',None))
            if policy_ids:
                policy_id=policy_ids[0];row['policy_id']=policy_id
                if policy_id not in policy_cache:
                    try:
                        recovery=reader.client(reader.oci.recovery.DatabaseRecoveryClient,region)
                        policy=recovery.get_protection_policy(policy_id).data
                        if policy.id!=policy_id:raise ValueError('Política retornou outro identificador.')
                        policy_cache[policy_id]={'policy_status':'passed','policy_name':policy.display_name,'policy_state':policy.lifecycle_state,'policy_retention_days':policy.backup_retention_period_in_days}
                        operations.append({'operation':'GetProtectionPolicy','region':region,'resource_id':policy_id,'status':'passed'})
                    except Exception as exc:
                        if getattr(exc,'status',None)==401:raise
                        policy_cache[policy_id]={'policy_status':'failed','policy_name':None,'policy_state':None,'policy_retention_days':None}
                        operations.append({'operation':'GetProtectionPolicy','region':region,'resource_id':policy_id,**safe_error(exc)})
                row.update(policy_cache[policy_id])
        except Exception as exc:
            if getattr(exc,'status',None)==401:raise
            complete=False
            operations.append({'operation':GETS[kind],'region':region,'resource_id':identifier,**safe_error(exc)})
        if kind=='AutonomousContainerDatabase':
            row.update(evaluation_basis='container_context',history_status='not_applicable',detail_status='passed' if row['config_status']=='passed' else 'failed')
            records.append(row);continue
        operation='ListBackups' if kind=='Database' else 'ListAutonomousDatabaseBackups'
        history=[];page=None;seen=set()
        try:
            for _ in range(10):
                options={'limit':100,**({'page':page} if page else {})}
                if kind=='Database':result=client.list_backups(database_id=identifier,**options)
                else:result=client.list_autonomous_database_backups(autonomous_database_id=identifier,**options)
                for backup in result.data:
                    owner=getattr(backup,'database_id',None) or getattr(backup,'autonomous_database_id',None)
                    if owner!=identifier:raise ValueError('Backup associado a outro banco.')
                    history.append({'backup_id':backup.id,'database_id':owner,'display_name':backup.display_name,
                        'backup_type':backup.type,'state':backup.lifecycle_state,'time_started':text_time(backup.time_started),
                        'time_ended':text_time(backup.time_ended),'retention_days':getattr(backup,'retention_period_in_days',None),
                        'available_until':text_time(getattr(backup,'time_available_till',None) or getattr(backup,'time_expiry_scheduled',None)),
                        'is_automatic':getattr(backup,'is_automatic',None),'is_restorable':getattr(backup,'is_restorable',None)})
                if len(history)>1000 or total_history+len(history)>5000:raise ValueError('Limite de histórico de backups excedido.')
                page=result.headers.get('opc-next-page')
                if not page:break
                if page in seen:raise ValueError('Paginação de backups repetida.')
                seen.add(page)
            else:raise ValueError('Histórico excedeu dez páginas; resultado parcial não é usado como total.')
            if len({item['backup_id'] for item in history})!=len(history):raise ValueError('Backups repetidos na listagem.')
            history.sort(key=lambda value:value['time_started'] or '',reverse=True)
            active=[item for item in history if item['state']=='ACTIVE']
            latest=history[0] if history and all(item['time_started'] for item in history) else {}
            row.update(history_status='passed',history_count=len(history),backups_json=json.dumps(history,ensure_ascii=False),
                latest_backup_state=latest.get('state'),latest_backup_started=latest.get('time_started'),latest_backup_ended=latest.get('time_ended'),
                latest_active_ended=max((item['time_ended'] for item in active),default=None) if all(item['time_ended'] for item in active) else None,
                failed_backup_count=sum(item['state']=='FAILED' for item in history))
            total_history+=len(history)
            operations.append({'operation':operation,'region':region,'resource_id':identifier,'status':'passed','returned':len(history)})
        except Exception as exc:
            if getattr(exc,'status',None)==401:raise
            complete=False
            operations.append({'operation':operation,'region':region,'resource_id':identifier,**safe_error(exc)})
        row['detail_status']='passed' if row['config_status']=='passed' and row['history_status']=='passed' else 'failed'
        records.append(row)
    parents={row['resource_id']:row for row in records if row['resource_type']!='PluggableDatabase'}
    inherited_fields=('auto_backup_enabled','recovery_window_days','adb_retention_days','long_term_retention_days','long_term_disabled',
        'backup_window','full_backup_window','full_backup_day','destination_types','policy_id','policy_name','policy_state','policy_retention_days','retention_lock',
        'latest_active_ended','service_last_backup_at','service_last_failed_at')
    for row in records:
        if row['resource_type']!='PluggableDatabase':continue
        parent=parents.get(row['parent_id'])
        if parent and row['inventory_detail_status']=='passed':
            row.update({key:parent[key] for key in inherited_fields})
            row.update(evaluation_basis='inherited',config_status='inherited',history_status='inherited',policy_status='inherited',
                       detail_status=parent['detail_status'],source='PARENT_DATABASE_METADATA')
    raw=json.dumps(records,ensure_ascii=False,sort_keys=True).encode()
    if len(raw)>8*1024*1024:raise ValueError('Captura de proteção excede 8 MiB.')
    (folder/'resources.json').write_bytes(raw)
    (folder/'inputs.json').write_text(json.dumps(inputs,ensure_ascii=False),encoding='utf-8')
    meta={'version':1,'source_type':'OCI_BACKUP_INVENTORY','data_kind':'partial','account_hash':reader.account_hash,
          'selected_regions':[region],'collected_at':utc_now(),'complete_tenancy':False,'sql_used':False,'restore_performed':False,
          'capture_complete':complete,'inventory_sha256':hashlib.sha256((folder/'inputs.json').read_bytes()).hexdigest(),
          'rows':len(records),'data_file':'resources.json','sha256':hashlib.sha256(raw).hexdigest(),'operations':operations}
    (folder/'capture.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'status':'captured' if complete else 'diagnostic_only','capture':str(folder),'rows':len(records),'sql_used':False,'restore_performed':False}
