"""Execução sequencial em pequenos lotes, com checkpoint e publicação regional."""

import json
import os
import subprocess
import uuid
from pathlib import Path

from oci_reader import OCIReader, safe_error, utc_now
from inventory_reader import collect_inventory
from database_reader import collect_databases
from backup_reader import collect_backups

ROOT = Path(__file__).resolve().parents[1]
COLLECTORS = {"inventory": collect_inventory, "databases": collect_databases,'backups':collect_backups}


def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, path)


def backend(python, workspace, command, *args):
    result = subprocess.run([str(python), str(ROOT/'backend/cloudscope_cli.py'), command, '--workspace', str(workspace), *map(str,args)],
                            capture_output=True, text=True, encoding='utf-8', env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUTF8='1'))
    if result.returncode:
        path=workspace.parent/'regional-backend-error.local.json'
        save(path,{'command':command,'returncode':result.returncode,'stdout':result.stdout[:8000],'stderr':result.stderr[:8000]})
        raise ValueError('Publicação regional não concluída. Veja as evidências privadas da execução.')
    return json.loads(result.stdout)


def run_regional(reader, config_file, profile, app_python, workspace, regions=None, modules=None, batch_size=2, refresh=False, resume=None):
    workspace = workspace.resolve()
    if workspace.is_relative_to(ROOT) and not workspace.is_relative_to(ROOT/'data'):
        raise ValueError('Execução regional real deve ficar em data/, fora dos diretórios públicos.')
    bound = backend(app_python,workspace,'regional-account')['account_hash']
    if bound and bound != reader.account_hash:
        raise ValueError('Perfil e bases locais pertencem a contas diferentes.')
    reader.discover()
    ready = sorted(item['region'] for item in reader.regions if item['status']=='READY')
    selected = ready if not regions or regions==['all'] else [reader.home_region] if regions==['home'] else sorted(set(regions))
    if not selected or any(region not in ready for region in selected) or not 1<=batch_size<=3:
        raise ValueError('Escopo ou tamanho do lote regional inválido.')
    modules = modules or ['inventory','databases']
    if not modules or any(module not in COLLECTORS for module in modules):
        raise ValueError('Módulo regional inválido.')
    if resume:
        state_path = resume.resolve()
        if state_path.is_relative_to(ROOT) and not state_path.is_relative_to(ROOT/'data') or state_path.stat().st_size>2*1024*1024:
            raise ValueError('Checkpoint fora de diretório privado ou acima do limite.')
        state = json.loads(state_path.read_text(encoding='utf-8'))
        plan = state['plan']
        if plan['account_hash']!=reader.account_hash or plan['kind']!='partial' or state['workspace']!=str(workspace) or any(region not in ready for region in plan['selected_regions']):
            raise ValueError('Checkpoint incompatível com conta, pasta ou regiões atuais.')
        selected,modules,batch_size,refresh = plan['selected_regions'],plan['modules'],plan['batch_size'],plan['refresh_existing']
    else:
        folder = workspace.parent/'regional-runs'/uuid.uuid4().hex
        folder.mkdir(parents=True,exist_ok=False)
        state_path = folder/'run.json'
        plan = {'version':1,'account_hash':reader.account_hash,'kind':'partial','home_region':reader.home_region,
                'regions':ready,'selected_regions':selected,'modules':modules,'batch_size':batch_size,
                'refresh_existing':refresh,'created_at':utc_now(),'discovery_operations':reader.operations}
        state = {'version':1,'workspace':str(workspace),'plan':plan,'results':{},'status':'running'}
    if not selected or any(region not in ready for region in selected) or not 1<=batch_size<=3 or any(module not in COLLECTORS for module in modules):
        raise ValueError('Escopo restaurado inválido.')
    folder = state_path.parent
    plan_path = folder/'plan.json';save(plan_path,plan)
    prepared = backend(app_python,workspace,'regional-prepare',plan_path)['modules']
    available = {module:{row['region'] for row in prepared[module]['coverage'] if row['snapshot_available'] and row['last_attempt_status']=='passed'} for module in modules}
    save(state_path,state)
    stop = False
    for offset in range(0,len(selected),batch_size):
        batch = selected[offset:offset+batch_size]
        print(json.dumps({'event':'batch_started','batch':offset//batch_size+1,'regions':batch}),flush=True)
        for region in batch:
            for module in modules:
                key = module+'@'+region
                previous = state['results'].get(key)
                if previous and previous.get('published') and region in available[module]:
                    continue
                if not refresh and region in available[module]:
                    state['results'][key] = {'region':region,'module':module,'status':'reused','published':True}
                    save(state_path,state);continue
                backend(app_python,workspace,'regional-start','--module',module,'--region',region)
                try:
                    current = OCIReader(config_file,profile)
                    if current.account_hash!=reader.account_hash:
                        raise ValueError('O perfil mudou de conta durante a execução.')
                    current.regions,current.compartments,current.home_region = reader.regions,reader.compartments,reader.home_region
                    if module=='backups':
                        inputs_path=folder/'backup-inputs'/(region+'.json')
                        backend(app_python,workspace,'backup-inputs','--region',region,'--output',inputs_path)
                        inputs=json.loads(inputs_path.read_text(encoding='utf-8'))
                        capture=collect_backups(current,folder/'captures'/module,inputs,region)
                    else:
                        capture = COLLECTORS[module](current,folder/'captures'/module,[region],discover=False)
                    result = backend(app_python,workspace,'regional-import','--module',module,capture['capture'])
                    state['results'][key] = {'region':region,'module':module,**result,'capture':capture['capture']}
                except Exception as exc:
                    error = safe_error(exc)
                    error_path=folder/(key.replace('@','-')+'-error.json');save(error_path,error)
                    backend(app_python,workspace,'regional-failure','--module',module,'--region',region,error_path)
                    state['results'][key] = {'region':region,'module':module,'published':False,**error}
                    if error.get('http_status')==401:
                        stop=True
                save(state_path,state)
                print(json.dumps({'event':'region_finished','region':region,'module':module,'status':state['results'][key]['status'],
                                  'published':state['results'][key]['published'],'rows':state['results'][key].get('rows')}),flush=True)
                if stop:break
            if stop:break
        for module in modules:
            backend(app_python,workspace,'regional-publish','--module',module)
        if stop:break
    final={module:backend(app_python,workspace,'regional-publish','--module',module) for module in modules}
    selected_coverage=[row for value in final.values() for row in value['coverage'] if row['region'] in selected]
    failures=any(not row['snapshot_available'] or row['last_attempt_status']!='passed' for row in selected_coverage)
    gaps=any(row['status']=='partial' for row in selected_coverage)
    state['status']='authentication_required' if stop else 'completed_with_failures' if failures else 'completed_with_gaps' if gaps else 'completed'
    state['coverage']=final
    state['finished_at']=utc_now();save(state_path,state)
    lines=['CLOUDSCOPE - COBERTURA REGIONAL PRIVADA',f"Estado: {state['status']}",f"Encerramento UTC: {state['finished_at']}",'Região | módulo | situação | registros | confirmados | data do snapshot']
    for module,value in final.items():
        for row in value['coverage']:
            lines.append(' | '.join(str(item) if item is not None else 'não confirmado' for item in (row['region'],module,row['status'],row['rows'],row['verified'],row['collected_at'])))
    (folder/'coverage-summary.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8-sig')
    summary={'status':state['status'],'report':str(state_path),'regions':len(selected),'modules':modules,'read_only':True,'sql_used':False}
    return summary
