"""Entrada por linha de comando; saída JSON com valores monetários como texto."""

import argparse
import csv
import json
import sys
from pathlib import Path

from duckdb import Error as DuckDBError

from cloudscope.demo import generate
from cloudscope.formats import DataError, inspect_file


def main() -> int:
    parser = argparse.ArgumentParser(description="CloudScope — ingestão local OCI")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("generate", help="Gerar exemplo inteiramente fictício")
    demo.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("inspect", help="Identificar cabeçalhos antes de importar")
    inspect.add_argument("file", type=Path)
    ingest = commands.add_parser("import", help="Validar e importar CSV/CSV.GZ para Parquet")
    ingest.add_argument("file", type=Path)
    ingest.add_argument("--store", type=Path, required=True)
    ingest.add_argument("--source-id", required=True)
    ingest.add_argument("--kind", choices=("synthetic", "observed", "partial"), required=True)
    query = commands.add_parser("summary", help="Consultar totais por moeda com DuckDB")
    query.add_argument("--store", type=Path, required=True)
    api_capture = commands.add_parser("import-usage-api", help="Validar snapshot agregado da API OCI e publicar Parquet")
    api_capture.add_argument("capture", type=Path)
    api_capture.add_argument("--store", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            result = generate(args.output)
        elif args.command == "inspect":
            result = inspect_file(args.file)
        elif args.command == "import-usage-api":
            from cloudscope.usage_api import import_snapshot
            result = import_snapshot(args.capture, args.store)
        else:
            from cloudscope.ingest import import_file, summary
            if args.command == "import":
                result = import_file(args.file, args.store, source_id=args.source_id, kind=args.kind)
            else:
                result = summary(args.store)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (DataError, ValueError, OSError, EOFError, csv.Error, DuckDBError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
