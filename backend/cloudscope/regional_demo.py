"""Cobertura fictícia: duas regiões com dados, uma vazia e uma não consultada."""

import hashlib
import json
import tempfile
from pathlib import Path

from .formats import DataError
from .regional import prepare,register_capture,publish

ACCOUNT=hashlib.sha256(b'demo-tenancy-ficticia').hexdigest()


def apply_regional_demo(workspace):
    plan={'version':1,'account_hash':ACCOUNT,'kind':'synthetic','regions':['sa-saopaulo-1','us-ashburn-1','eu-frankfurt-1','us-phoenix-1'],'modules':['inventory','databases']}
    prepare(workspace,plan)
    for module in plan['modules']:
        store=workspace.parent/module
        if not (store/'regions/eu-frankfurt-1/manifest.json').exists():
            with tempfile.TemporaryDirectory(prefix='cloudscope-regional-empty-') as directory:
                folder=Path(directory);raw=b'[]'
                meta={'version':1,'source_type':'OCI_INVENTORY' if module=='inventory' else 'OCI_DATABASE_INVENTORY',
                      'data_kind':'synthetic','account_hash':ACCOUNT,'selected_regions':['eu-frankfurt-1'],
                      'collected_at':'2026-01-13T00:00:00Z','search_complete':True,'discovery_complete':True,'sql_used':False,
                      'roots':[],'child_lists':[],'rows':0,'data_file':'resources.json','sha256':hashlib.sha256(raw).hexdigest(),
                      'operations':[{'operation':'SearchResources','region':'eu-frankfurt-1','status':'passed','returned':0}]}
                (folder/'capture.json').write_text(json.dumps(meta),encoding='utf-8');(folder/'resources.json').write_bytes(raw)
                register_capture(workspace,module,folder)
        publish(store)
    return {'status':'demo_ready','workspace':str(workspace),'kind':'synthetic','regions':4}


def generate_regional_demo(output):
    from .databases import workspace_account
    from .demo import generate
    from .ingest import import_file
    from .inventory_demo import generate_inventory_demo
    from .database_demo import generate_database_demo
    workspace=output/'store'
    existing=workspace_account(workspace)
    if existing and existing!=ACCOUNT:
        raise DataError('A pasta escolhida pertence a dados reais/outra conta; use uma pasta de demonstração separada.')
    sample=generate(output/'input')
    import_file(Path(sample['csv']),workspace,source_id='demo-v1',kind='synthetic')
    for module,generator in [('inventory',generate_inventory_demo),('databases',generate_database_demo)]:
        path=output/module/'manifest.json'
        current=json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
        if not current or not current.get('regional_mode'):
            generator(output/module)
    return apply_regional_demo(workspace)
