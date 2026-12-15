"""Exportação pública: só gera e processa o exemplo fictício interno."""

import json
import tempfile
from pathlib import Path

from cloudscope.analytics import snapshot
from cloudscope.demo import generate
from cloudscope.ingest import import_file
from cloudscope.inventory import inventory_dashboard
from cloudscope.inventory_demo import generate_inventory_demo
from cloudscope.database_demo import generate_database_demo
from cloudscope.databases import database_dashboard
from cloudscope.regional_demo import apply_regional_demo
from cloudscope.backup_demo import generate_backup_demo
from cloudscope.backups import backup_dashboard

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix="cloudscope-public-demo-") as directory:
        root = Path(directory)
        sample = generate(root / "input")
        import_file(Path(sample["csv"]), root / "store", source_id="demo-v1", kind="synthetic")
        result = snapshot(root / "store")
        if result["metadata"]["kind"] != "synthetic" or result["summary"]["rows"] != 84:
            raise ValueError("A publicação só permite o exemplo fictício interno de 84 registros.")
        target = ROOT / "frontend/public/demo.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        generate_inventory_demo(root / "inventory")
        inventory = inventory_dashboard(root / "inventory")
        if inventory["metadata"]["kind"] != "synthetic" or inventory["summary"]["observed"] != 8:
            raise ValueError("A publicação do inventário aceita somente os oito recursos fictícios internos.")
        (target.parent / "inventory-demo.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
        generate_database_demo(root / "databases")
        databases = database_dashboard(root / "databases")
        if databases["metadata"]["kind"] != "synthetic" or databases["summary"]["observed"] != 10:
            raise ValueError("A publicação de bancos aceita somente dez recursos fictícios internos.")
        (target.parent / "database-demo.json").write_text(json.dumps(databases, ensure_ascii=False, indent=2), encoding="utf-8")
        apply_regional_demo(root / 'store')
        inventory=inventory_dashboard(root/'inventory')
        databases=database_dashboard(root/'databases')
        if inventory['metadata']['kind']!='synthetic' or databases['metadata']['kind']!='synthetic':
            raise ValueError('A cobertura pública aceita somente fixtures sintéticos.')
        (target.parent/'inventory-demo.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf-8')
        (target.parent/'database-demo.json').write_text(json.dumps(databases,ensure_ascii=False,indent=2),encoding='utf-8')
        generate_backup_demo(root/'store')
        protection=backup_dashboard(root/'backups',page_size=100)
        if protection['metadata']['kind']!='synthetic' or protection['summary']['observed']!=6:
            raise ValueError('A proteção pública aceita somente seis entidades fictícias internas.')
        for row in protection['records']:
            if not row['resource_id'].startswith('demo-'):raise ValueError('Identificador público inválido.')
            detail=backup_dashboard(root/'backups',resource_id=row['resource_id'],region=row['region'])
            row['backups']=detail['records'][0]['backups']
        (target.parent/'backup-demo.json').write_text(json.dumps(protection,ensure_ascii=False,indent=2),encoding='utf-8')
        print("Snapshot público gerado exclusivamente com dados fictícios: 84 registros, USD 1333.50000000.")


if __name__ == "__main__":
    main()
