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
    args = parser.parse_args()
    try:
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
