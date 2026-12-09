"""Metadados de proteção e histórico; não aprova SLA nem comprova restauração."""

import hashlib
import json
import os
import re
import uuid
from pathlib import Path

import duckdb

from .backup_contract import BOOLS,COLUMNS,HISTORY_FIELDS,INTS,PROFILE,SCHEMA,TYPES
from .databases import workspace_account
from .formats import DataError
from .ingest import parse_time,stamp,writer_lock
from .inventory import operations_summary
from .regional import REGIONAL_PROFILES,decorate_view,safe_parquet,atomic_json

ROOT=Path(__file__).resolve().parents[2]
GETS={'Database':'GetDatabase','AutonomousDatabase':'GetAutonomousDatabase','AutonomousContainerDatabase':'GetAutonomousContainerDatabase'}
OPS={'ReadDatabaseInventory','ListBackups','ListAutonomousDatabaseBackups','GetProtectionPolicy',*GETS.values()}


def export_inputs(workspace,region,output):
    if not re.fullmatch(r'[a-z]{2}-[a-z0-9-]+-\d+',region):raise DataError('Região inválida.')
    account=workspace_account(workspace)
    store=workspace.parent/'databases'
    manifest_path=store/'regions'/region/'manifest.json' if (store/'regional-index.json').exists() else store/'manifest.json'
    if not manifest_path.exists():raise DataError('A região não tem inventário de bancos válido; consulte bancos primeiro.')
    meta=json.loads(manifest_path.read_text(encoding='utf-8'))
    if meta['account_hash']!=account or meta['current']['regions']!=[region]:
        raise DataError('Inventário de bancos incompatível com a conta/região.')
    attempt_path=manifest_path.parent/'last-attempt.json'
    attempt=json.loads(attempt_path.read_text(encoding='utf-8')) if attempt_path.exists() else None
    if attempt and attempt['status']!='passed':raise DataError('A última descoberta de bancos da região não foi concluída.')
    current=meta['current'];path=safe_parquet(manifest_path.parent,current['parquet'])
    with duckdb.connect(':memory:') as connection:
        data=connection.read_parquet(str(path));names=data.columns
        records=[dict(zip(names,row)) for row in data.fetchall()]
    fields=('resource_id','resource_type','display_name','region','compartment_id','compartment_name','parent_id','state','detail_status')
    value={'version':1,'account_hash':account,'kind':meta['kind'],'region':region,'source_status':'passed',
           'inventory_collected_at':current['collected_at'],'inventory_capture_hash':current['capture_hash'],
           'records':[{key:row[key] for key in fields} for row in records]}
    target=output.resolve()
    if value['kind']!='synthetic' and target.is_relative_to(ROOT) and not target.is_relative_to(ROOT/'data'):
        raise DataError('Entradas reais devem ficar em data/, fora dos diretórios públicos.')
    atomic_json(target,value)
    return {'file':str(target),'rows':len(records)}


def validate(folder,expected_account=None):
    paths=[folder/'capture.json',folder/'resources.json',folder/'inputs.json']
    if any(path.stat().st_size>8*1024*1024 for path in paths):raise DataError('Captura de proteção excede os limites.')
    meta_raw,raw,input_raw=[path.read_bytes() for path in paths]
    meta,rows,inputs=json.loads(meta_raw),json.loads(raw),json.loads(input_raw)
    if meta.get('version')!=1 or meta.get('source_type')!='OCI_BACKUP_INVENTORY' or meta.get('data_kind') not in ('partial','synthetic') or meta.get('sql_used') is not False or meta.get('restore_performed') is not False:
        raise DataError('Contrato de proteção somente leitura inválido.')
    account=meta.get('account_hash')
    if not isinstance(account,str) or not re.fullmatch('[a-f0-9]{64}',account) or expected_account and account!=expected_account or inputs.get('account_hash')!=account:
        raise DataError('Proteção e inventário pertencem a contas diferentes.')
    if hashlib.sha256(raw).hexdigest()!=meta.get('sha256') or hashlib.sha256(input_raw).hexdigest()!=meta.get('inventory_sha256'):
        raise DataError('Hash da proteção ou inventário de origem divergente.')
    regions=meta.get('selected_regions',[])
    if len(regions)!=1 or not re.fullmatch(r'[a-z]{2}-[a-z0-9-]+-\d+',regions[0]) or inputs.get('region')!=regions[0] or inputs.get('source_status')!='passed' or inputs.get('version')!=1 or inputs.get('kind')!=meta['data_kind']:
        raise DataError('Escopo regional ou inventário de origem inválido.')
    parse_time(meta['collected_at']);parse_time(inputs['inventory_collected_at'])
    if type(meta.get('capture_complete')) is not bool or not isinstance(rows,list) or len(rows)>1000 or len(rows)!=meta.get('rows'):
        raise DataError('Diagnóstico ou contagem de proteção inválidos.')
    source={row['resource_id']:row for row in inputs['records']}
    if len(source)!=len(inputs['records']) or len(rows)!=len(source):raise DataError('Alvos de proteção divergentes do inventário.')
    ops=operations_summary(meta.get('operations'),OPS,4000)
    if any(op['region']!=regions[0] for op in meta['operations']):raise DataError('Operação fora da região da captura.')
    proof={(op['operation'],op.get('resource_id'),op['status']) for op in meta['operations']}
    indexed={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!=set(COLUMNS):raise DataError('Campos inesperados: credenciais não fazem parte da proteção.')
        for key,value in row.items():
            valid=(value is None or type(value) is bool) if key in BOOLS else (value is None or type(value) is int and 0<=value<=1_000_000) if key in INTS else (value is None or isinstance(value,str) and len(value)<=(6*1024*1024 if key=='backups_json' else 4096))
            if not valid:raise DataError('Metadado de proteção inválido.')
        identifier=row['resource_id'];kind=row['resource_type'];original=source.get(identifier)
        if identifier in indexed or not original or kind not in TYPES or row['region']!=regions[0] or original['resource_type']!=kind or original['parent_id']!=row['parent_id']:
            raise DataError('Alvo duplicado ou fora do inventário autorizado.')
        indexed[identifier]=row
        if any(row[key]!=original[key] for key in ('display_name','region','compartment_id','compartment_name')) or row['inventory_detail_status']!=original['detail_status'] or row['inventory_observed_at']!=inputs['inventory_collected_at']:
            raise DataError('Proveniência do inventário não corresponde à proteção.')
        if row['restore_tested'] is not False or row['detail_status'] not in ('passed','failed'):
            raise DataError('Restauração não foi testada por este módulo.')
        for key in ('inventory_observed_at','latest_backup_started','latest_backup_ended','latest_active_ended','service_last_backup_at','service_last_failed_at'):
            if row[key]:parse_time(row[key])
        if kind=='PluggableDatabase':
            if row['evaluation_basis'] not in ('inherited','parent_unknown') or any(row[key] is not None for key in ('history_count','backups_json','latest_backup_state','latest_backup_started','latest_backup_ended','failed_backup_count')):
                raise DataError('PDB não recebe histórico independente ou quantidade presumida.')
            continue
        if row['evaluation_basis'] not in ('direct','container_context') or row['config_status'] not in ('passed','failed') or (GETS[kind],identifier,row['config_status']) not in proof:
            raise DataError('Configuração não comprovada por consulta OCI.')
        destinations=json.loads(row['destination_types'])
        if not isinstance(destinations,list) or any(not isinstance(value,str) or len(value)>80 for value in destinations):raise DataError('Destinos de backup inválidos.')
        if kind!='Database' and row['auto_backup_enabled'] is not None:raise DataError('Ativação automática não é inferida para este tipo.')
        if row['policy_status'] not in ('not_reported','passed','failed'):raise DataError('Situação de política inválida.')
        if row['policy_status']=='passed' and (not row['policy_id'] or ('GetProtectionPolicy',row['policy_id'],'passed') not in proof):
            raise DataError('Política de proteção não comprovada.')
        if row['policy_status']=='failed' and any(row[key] is not None for key in ('policy_name','policy_state','policy_retention_days')):
            raise DataError('Política desconhecida não pode receber valores presumidos.')
        if kind=='AutonomousContainerDatabase':
            if row['history_status']!='not_applicable' or any(row[key] is not None for key in ('history_count','backups_json','latest_backup_state','latest_backup_started','latest_backup_ended','failed_backup_count','latest_active_ended')):raise DataError('Contêiner autônomo não recebe histórico independente presumido.')
            continue
        operation='ListBackups' if kind=='Database' else 'ListAutonomousDatabaseBackups'
        if row['history_status'] not in ('passed','failed') or (operation,identifier,row['history_status']) not in proof:
            raise DataError('Consulta de histórico não comprovada.')
        if row['history_status']!='passed':
            if any(row[key] is not None for key in ('history_count','latest_backup_state','latest_backup_started','latest_backup_ended','latest_active_ended','failed_backup_count','backups_json')):
                raise DataError('Histórico incompleto não pode virar zero ou último backup.')
            continue
        history=json.loads(row['backups_json'])
        if not isinstance(history,list) or len(history)>1000 or len(history)!=row['history_count'] or len({item['backup_id'] for item in history})!=len(history):
            raise DataError('Histórico de backups duplicado ou divergente.')
        for item in history:
            if set(item)!=set(HISTORY_FIELDS) or item['database_id']!=identifier:raise DataError('Backup de outro banco ou com campos não permitidos.')
            if any(value is not None and (not isinstance(value,str) or len(value)>4096) for key,value in item.items() if key not in ('is_automatic','is_restorable','retention_days')):raise DataError('Campo de histórico inválido.')
            if not isinstance(item['backup_id'],str) or not item['backup_id']:raise DataError('Backup sem identificador.')
            for key in ('is_automatic','is_restorable'):
                if item[key] is not None and type(item[key]) is not bool:raise DataError('Indicador de backup inválido.')
            if item['retention_days'] is not None and (type(item['retention_days']) is not int or not 0<=item['retention_days']<=1_000_000):raise DataError('Retenção de backup inválida.')
            for key in ('time_started','time_ended','available_until'):
                if item[key]:parse_time(item[key])
        latest=max(history,key=lambda item:parse_time(item['time_started']),default={}) if all(item['time_started'] for item in history) else {}
        active_rows=[item for item in history if item['state']=='ACTIVE']
        active=max((item['time_ended'] for item in active_rows),key=parse_time,default=None) if all(item['time_ended'] for item in active_rows) else None
        if row['latest_backup_state']!=latest.get('state') or row['latest_backup_started']!=latest.get('time_started') or row['latest_backup_ended']!=latest.get('time_ended') or row['latest_active_ended']!=active or row['failed_backup_count']!=sum(item['state']=='FAILED' for item in history):
            raise DataError('Resumo de backups diverge do histórico preservado.')
    inherit=('auto_backup_enabled','recovery_window_days','adb_retention_days','long_term_retention_days','long_term_disabled','backup_window','full_backup_window','full_backup_day','destination_types','policy_id','policy_name','policy_state','policy_retention_days','retention_lock','latest_active_ended','service_last_backup_at','service_last_failed_at')
    for row in rows:
        if row['resource_type']!='PluggableDatabase':continue
        parent=indexed.get(row['parent_id'])
        if row['evaluation_basis']=='inherited':
            if not parent or parent['resource_type']!='Database' or row['inventory_detail_status']!='passed' or any(row[key]!=parent[key] for key in inherit):raise DataError('Proteção herdada não corresponde ao CDB confirmado.')
            if row['detail_status']!=parent['detail_status']:raise DataError('PDB não pode afirmar confirmação além do pai.')
            if (row['config_status'],row['history_status'],row['source'])!=('inherited','inherited','PARENT_DATABASE_METADATA'):raise DataError('Origem herdada inválida.')
        elif row['detail_status']!='failed' or row['config_status']!='parent_unknown' or row['history_status']!='parent_unknown' or any(row[key] is not None for key in inherit if key!='destination_types') or row['destination_types']!='[]':
            raise DataError('PDB sem pai confirmado permanece não avaliado.')
    if meta['capture_complete'] and any(row['config_status']=='failed' or row['history_status']=='failed' for row in rows if row['resource_type']!='PluggableDatabase'):
        raise DataError('Falha de configuração/histórico impede substituir snapshot válido.')
    return meta,rows,ops,hashlib.sha256(meta_raw+raw+input_raw).hexdigest()


def import_backups(folder,store,expected_account=None):
    meta,rows,ops,digest=validate(folder,expected_account)
    if meta['data_kind']!='synthetic':
        for path in (folder.resolve(),store.resolve()):
            if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT/'data'):raise DataError('Proteção real deve ficar em data/.')
    with writer_lock(store):
        target=store/'manifest.json';attempt_path=store/'last-attempt.json'
        previous=json.loads(target.read_text(encoding='utf-8')) if target.exists() else None
        old_attempt=json.loads(attempt_path.read_text(encoding='utf-8')) if attempt_path.exists() else None
        for data in (previous,old_attempt):
            if data and (data['account_hash']!=meta['account_hash'] or data['kind']!=meta['data_kind']):raise DataError('Base de proteção de outra conta/tipo.')
        if previous and (previous.get('profile')!=PROFILE or parse_time(meta['collected_at'])<parse_time(previous['current']['collected_at'])):raise DataError('Perfil incompatível ou captura anterior ao snapshot ativo.')
        attempt={'account_hash':meta['account_hash'],'kind':meta['data_kind'],'checked_at':meta['collected_at'],'regions':meta['selected_regions'],'operations':ops,'status':'pending' if meta['capture_complete'] else 'failed'}
        atomic_json(attempt_path,attempt)
        if not meta['capture_complete']:return {'status':'retained_previous' if previous else 'diagnostic_only','published':False,'rows':None}
        if previous and any(item['capture_hash']==digest for item in previous['snapshots']):
            attempt['status']='passed';atomic_json(attempt_path,attempt);return {'status':'already_imported','published':True,'rows':previous['current']['rows']}
        uid=uuid.uuid4().hex;pending=store/f'.pending-{uid}.parquet'
        try:
            with duckdb.connect(':memory:') as connection:
                connection.execute(f'CREATE TABLE protection ({SCHEMA})')
                if rows:
                    connection.execute('BEGIN');connection.executemany('INSERT INTO protection VALUES ('+','.join('?' for _ in COLUMNS)+')',[[row[key] for key in COLUMNS] for row in rows]);connection.execute('COMMIT')
                connection.sql('SELECT * FROM protection ORDER BY region,resource_id').write_parquet(str(pending),compression='zstd')
                if connection.read_parquet(str(pending)).order('region,resource_id').fetchall()!=[tuple(row[key] for key in COLUMNS) for row in sorted(rows,key=lambda row:(row['region'],row['resource_id']))]:raise DataError('Reconciliação integral da proteção falhou.')
            relative=f'parquet/{uid}.parquet';(store/'parquet').mkdir(exist_ok=True);os.replace(pending,store/relative)
            current={'capture_hash':digest,'parquet':relative,'rows':len(rows),'detail_failures':sum(row['detail_status']=='failed' for row in rows),'collected_at':meta['collected_at'],'regions':meta['selected_regions'],'operations':ops}
            manifest=previous or {'version':1,'profile':PROFILE,'account_hash':meta['account_hash'],'kind':meta['data_kind'],'snapshots':[]}
            manifest['snapshots'].append(current);manifest.update(current=current,updated_at=stamp());atomic_json(target,manifest)
            attempt['status']='passed';atomic_json(attempt_path,attempt)
        finally:pending.unlink(missing_ok=True)
    return {'status':'imported','published':True,'rows':len(rows),'detail_failures':current['detail_failures'],'restore_performed':False}


def backup_dashboard(store,*,expected_account=None,resource_type=None,region=None,compartment=None,basis=None,auto=None,state=None,q='',page=1,page_size=20,resource_id=None):
    if page<1 or not 1<=page_size<=100:raise DataError('Paginação de proteção inválida.')
    manifest_path,attempt_path=store/'manifest.json',store/'last-attempt.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else None
    attempt=json.loads(attempt_path.read_text(encoding='utf-8')) if attempt_path.exists() else None
    for value in (manifest,attempt):
        if value and expected_account and value['account_hash']!=expected_account:raise DataError('Proteção pertence a outra conta.')
    public_attempt={key:attempt[key] for key in ('status','checked_at','regions','operations')} if attempt else None
    if not manifest:
        return decorate_view({'status':'failed' if attempt and attempt['status']!='passed' else 'no_data','metadata':None,'last_attempt':public_attempt,
            'options':None,'summary':None,'records':[],'pagination':{'page':1,'page_size':page_size,'total':None,'pages':0}},attempt=attempt,selected_region=region)
    if manifest.get('version')!=1 or manifest.get('profile') not in (PROFILE,REGIONAL_PROFILES[PROFILE]):raise DataError('Manifesto de proteção incompatível.')
    current=manifest['current'];path=safe_parquet(store,current['parquet'])
    with duckdb.connect(':memory:') as connection:
        connection.read_parquet(str(path)).create_view('protection')
        options={'regions':current['regions'],'types':list(TYPES),'bases':['direct','inherited','parent_unknown','container_context'],
                 'states':[row[0] for row in connection.sql('SELECT DISTINCT inventory_state FROM protection WHERE inventory_state IS NOT NULL ORDER BY 1').fetchall()],
                 'compartments':[{'id':row[0],'name':row[1]} for row in connection.sql('SELECT DISTINCT compartment_id,compartment_name FROM protection ORDER BY 2,1').fetchall()]}
        clauses,args=[],[]
        for field,value in [('resource_type',resource_type),('region',region),('compartment_id',compartment),('evaluation_basis',basis),('resource_id',resource_id),('inventory_state',state)]:
            if value:clauses.append(field+'=?');args.append(value)
        if auto:
            clauses.append('auto_backup_enabled IS NULL' if auto=='unknown' else 'auto_backup_enabled=?')
            if auto!='unknown':args.append(auto=='enabled')
        if q.strip():clauses.append("contains(lower(concat_ws(' ',display_name,resource_id,compartment_name,policy_name)),lower(?))");args.append(q.strip())
        where=' WHERE '+' AND '.join(clauses) if clauses else ''
        counts=connection.execute("SELECT count(*),count(*) FILTER(WHERE evaluation_basis='direct' AND config_status='passed' AND history_status='passed'),count(*) FILTER(WHERE evaluation_basis='direct' AND auto_backup_enabled=true),count(*) FILTER(WHERE evaluation_basis='direct' AND latest_active_ended IS NOT NULL),count(*) FILTER(WHERE detail_status='failed' OR policy_status='failed'),count(*) FILTER(WHERE evaluation_basis='inherited') FROM protection"+where,args).fetchone()
        pages=(counts[0]+page_size-1)//page_size;selected=min(page,max(pages,1))
        select=','.join(key for key in COLUMNS if key!='backups_json')
        cursor=connection.execute('SELECT '+select+' FROM protection'+where+' ORDER BY display_name NULLS LAST,region,resource_id LIMIT ? OFFSET ?',[*args,page_size,(selected-1)*page_size])
        columns=[item[0] for item in cursor.description];records=[dict(zip(columns,row)) for row in cursor.fetchall()]
        parents={(row[0],row[1]):row[2] for row in connection.sql('SELECT region,resource_id,display_name FROM protection').fetchall()}
        for row in records:row['parent_name']=parents.get((row['region'],row['parent_id']))
        if resource_id:
            for row in records:
                text=connection.execute('SELECT backups_json FROM protection WHERE resource_id=? AND region=?',[row['resource_id'],row['region']]).fetchone()[0]
                row['backups']=json.loads(text) if text is not None else None
    view={'status':'available' if counts[0] else 'no_matches' if any((resource_type,region,compartment,basis,auto,state,q.strip())) else 'empty_inventory',
        'metadata':{'kind':manifest['kind'],'profile':manifest['profile'],'collected_at':current['collected_at'],'regions':current['regions'],
            'version':hashlib.sha256(json.dumps(current,sort_keys=True).encode()).hexdigest(),'operations':current['operations'],
            'complete_tenancy':False,'sql_used':False,'restore_tested':False,'rpo_target':None,'retention_target':None,
            'history_scope':'Database ListBackups / ListAutonomousDatabaseBackups; outras fontes podem existir'},
        'last_attempt':public_attempt,'options':options,'summary':dict(zip(('observed','evaluated_databases','automatic_enabled','with_active_backup','query_gaps','inherited_pdbs'),counts)),
        'records':records,'pagination':{'page':selected,'page_size':page_size,'total':counts[0],'pages':pages}}
    return decorate_view(view,current,attempt,region)
