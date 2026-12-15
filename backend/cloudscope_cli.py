"""Entrada por linha de comando; saída JSON com valores monetários como texto."""

import argparse
import csv
import json
import sys
from pathlib import Path

from duckdb import Error as DuckDBError

from cloudscope.demo import generate
from cloudscope.formats import CSV_PROFILES, DataError, inspect_file


def main() -> int:
    parser = argparse.ArgumentParser(description="CloudScope — ingestão local OCI")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("generate", help="Gerar exemplo inteiramente fictício")
    demo.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("inspect", help="Identificar cabeçalhos antes de importar")
    inspect.add_argument("file", type=Path)
    inspect.add_argument("--profile", choices=CSV_PROFILES, default=CSV_PROFILES[0])
    ingest = commands.add_parser("import", help="Validar e importar CSV/CSV.GZ para Parquet")
    ingest.add_argument("file", type=Path)
    ingest.add_argument("--store", type=Path, required=True)
    ingest.add_argument("--source-id", required=True)
    ingest.add_argument("--kind", choices=("synthetic", "observed", "partial"), required=True)
    ingest.add_argument("--profile", choices=CSV_PROFILES, default=CSV_PROFILES[0])
    query = commands.add_parser("summary", help="Consultar totais por moeda com DuckDB")
    query.add_argument("--store", type=Path, required=True)
    api_capture = commands.add_parser("import-usage-api", help="Validar snapshot agregado da API OCI e publicar Parquet")
    api_capture.add_argument("capture", type=Path)
    api_capture.add_argument("--store", type=Path, required=True)
    audit = commands.add_parser("audit-csv-capture", help="Conferir linhas e totais; arquivos rejeitados não publicam base financeira")
    audit.add_argument("capture", type=Path)
    audit.add_argument("--expected-account-hash")
    inventory = commands.add_parser("import-inventory", help="Validar snapshot de inventário e publicar Parquet separado dos custos")
    inventory.add_argument("capture", type=Path)
    inventory.add_argument("--store", type=Path, required=True)
    inventory.add_argument("--expected-account-hash")
    inventory_demo = commands.add_parser("inventory-demo", help="Gerar inventário inteiramente fictício")
    inventory_demo.add_argument("--store", type=Path, required=True)
    dbs = commands.add_parser("import-databases", help="Validar inventário de bancos sem SQL")
    dbs.add_argument("capture", type=Path)
    dbs.add_argument("--store", type=Path, required=True)
    dbs.add_argument("--expected-account-hash")
    db_demo = commands.add_parser("database-demo", help="Gerar bancos e vínculos inteiramente fictícios")
    db_demo.add_argument("--store", type=Path, required=True)
    regional_account = commands.add_parser("regional-account", help="Conferir vínculo local antes de novas consultas")
    regional_account.add_argument("--workspace", type=Path, required=True)
    backup_inputs=commands.add_parser('backup-inputs',help='Preparar alvos a partir do inventário validado de bancos')
    backup_inputs.add_argument('--workspace',type=Path,required=True)
    backup_inputs.add_argument('--region',required=True)
    backup_inputs.add_argument('--output',type=Path,required=True)
    backup_demo=commands.add_parser('backup-demo',help='Gerar proteção e histórico inteiramente fictícios')
    backup_demo.add_argument('--workspace',type=Path,required=True)
    backup_review = commands.add_parser('backup-review', help='Revisar fatos de proteção em relatório privado, sem consultar OCI')
    backup_review.add_argument('--workspace', type=Path, required=True)
    backup_review.add_argument('--output', type=Path, required=True)
    finance_import = commands.add_parser('import-finance', help='Validar catálogo financeiro separado dos custos')
    finance_import.add_argument('capture', type=Path)
    finance_import.add_argument('--workspace', type=Path, required=True)
    finance_demo = commands.add_parser('finance-demo', help='Gerar finanças e cenários fictícios')
    finance_demo.add_argument('--workspace', type=Path, required=True)
    finance_failure = commands.add_parser('finance-failure', help='Registrar erro sanitizado sem substituir o catálogo financeiro')
    finance_failure.add_argument('error', type=Path)
    finance_failure.add_argument('--workspace', type=Path, required=True)
    project = commands.add_parser('finance-project', help='Executar cenário local explícito, sem consultar a OCI')
    project.add_argument('scenario', type=Path)
    project.add_argument('--workspace', type=Path, required=True)
    project.add_argument('--output', type=Path, required=True)
    regional_prepare = commands.add_parser("regional-prepare", help="Preparar catálogo preservando snapshots legados")
    regional_prepare.add_argument("plan", type=Path)
    regional_prepare.add_argument("--workspace", type=Path, required=True)
    regional_demo = commands.add_parser('regional-demo',help='Gerar cobertura regional inteiramente fictícia em pasta própria')
    regional_demo.add_argument('--output',type=Path,required=True)
    for name in ("regional-publish", "regional-start", "regional-import", "regional-failure"):
        command = commands.add_parser(name)
        command.add_argument("--workspace", type=Path, required=True)
        command.add_argument("--module", choices=("inventory", "databases",'backups'), required=True)
        if name in ("regional-start", "regional-failure"):
            command.add_argument("--region", required=True)
        if name in ("regional-import", "regional-failure"):
            command.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'finance-failure':
            from cloudscope.finance import record_failure
            if args.error.stat().st_size > 4096: raise DataError('Diagnóstico excede o limite.')
            print(json.dumps(record_failure(args.workspace, json.loads(args.error.read_text(encoding='utf-8-sig'))), ensure_ascii=True)); return 0
        if args.command == 'import-finance':
            from cloudscope.finance import import_finance
            from cloudscope.databases import workspace_account
            result = import_finance(args.capture, args.workspace.parent / 'finance', workspace_account(args.workspace))
            print(json.dumps(result, ensure_ascii=True)); return 0 if result['published'] else 2
        if args.command == 'finance-demo':
            from cloudscope.finance_demo import generate_finance_demo
            print(json.dumps(generate_finance_demo(args.workspace), ensure_ascii=True)); return 0
        if args.command == 'finance-project':
            from cloudscope.finance_scenario import export_scenario
            print(json.dumps(export_scenario(args.workspace, args.scenario, args.output), ensure_ascii=True)); return 0
        if args.command == 'backup-review':
            from cloudscope.backup_review import export_review
            print(json.dumps(export_review(args.workspace, args.output), ensure_ascii=True))
            return 0
        if args.command=='backup-demo':
            from cloudscope.backup_demo import generate_backup_demo
            print(json.dumps(generate_backup_demo(args.workspace),ensure_ascii=True));return 0
        if args.command=='backup-inputs':
            from cloudscope.backups import export_inputs
            print(json.dumps(export_inputs(args.workspace,args.region,args.output),ensure_ascii=True));return 0
        if args.command=='regional-demo':
            from cloudscope.regional_demo import generate_regional_demo
            print(json.dumps(generate_regional_demo(args.output),ensure_ascii=True));return 0
        if args.command.startswith("regional-"):
            from cloudscope.databases import workspace_account
            from cloudscope import regional
            if args.command == "regional-account":
                result = {"account_hash": workspace_account(args.workspace)}
            elif args.command == "regional-prepare":
                result = regional.prepare(args.workspace, json.loads(args.plan.read_text(encoding="utf-8")))
            elif args.command == "regional-publish":
                result = regional.publish(regional.module_store(args.workspace, args.module))
            elif args.command == "regional-import":
                result = regional.register_capture(args.workspace, args.module, args.file)
            else:
                result = regional.record_attempt(args.workspace, args.module, args.region, pending=args.command == "regional-start",
                    error=json.loads(args.file.read_text(encoding="utf-8")) if args.command == "regional-failure" else None)
            print(json.dumps(result, ensure_ascii=True))
            return 0
        if args.command == "generate":
            result = generate(args.output)
        elif args.command == "inspect":
            result = inspect_file(args.file, args.profile)
        elif args.command == "import-usage-api":
            from cloudscope.usage_api import import_snapshot
            result = import_snapshot(args.capture, args.store)
        elif args.command == "audit-csv-capture":
            from cloudscope.csv_audit import audit_capture
            report = audit_capture(args.capture, args.expected_account_hash)
            result = {key: report[key] for key in ("status", "files", "files_passed", "files_blocked", "report", "complete_tenancy")}
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if result["status"] == "passed" else 2
        elif args.command == "import-inventory":
            from cloudscope.inventory import import_inventory
            result = import_inventory(args.capture, args.store, args.expected_account_hash)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if result["published"] else 2
        elif args.command == "inventory-demo":
            from cloudscope.inventory_demo import generate_inventory_demo
            result = generate_inventory_demo(args.store)
        elif args.command == "import-databases":
            from cloudscope.databases import import_databases
            result = import_databases(args.capture, args.store, args.expected_account_hash)
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0 if result["published"] else 2
        elif args.command == "database-demo":
            from cloudscope.database_demo import generate_database_demo
            result = generate_database_demo(args.store)
        else:
            from cloudscope.ingest import import_file, summary
            if args.command == "import":
                result = import_file(args.file, args.store, source_id=args.source_id, kind=args.kind, profile=args.profile)
            else:
                result = summary(args.store)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (DataError, ValueError, OSError, EOFError, csv.Error, DuckDBError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
