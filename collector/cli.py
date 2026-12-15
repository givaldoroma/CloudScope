"""Interface do coletor Python 3.13. Saída de controle sem valores de credenciais."""

import argparse
import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from oci_reader import GROUPS, OCIReader, safe_error, utc_now
from cost_reports import console_result, test_cost_reports
from csv_download import download_reports
from inventory_reader import collect_inventory
from database_reader import collect_databases
from regional_runner import run_regional

ROOT = Path(__file__).resolve().parents[1]


def collect(reader, day, output):
    if day >= datetime.now(timezone.utc).date():
        raise ValueError("A primeira versão coleta somente dias UTC anteriores ao atual.")
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise ValueError("Capturas reais devem ficar em data/, fora dos arquivos públicos.")
    capture = target / (day.isoformat() + "-" + uuid.uuid4().hex)
    capture.mkdir(parents=True, exist_ok=False)
    try:
        reader.discover()
        reader.check_cost_reports()
        detailed = reader.query_costs(day, capture / "groups")
        reference = reader.query_costs(day, capture / "reference", ["service"])
        coverage = reader.coverage()
        (capture / "coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")
        for entry in detailed["pages"]:
            entry["file"] = "groups/" + entry["file"]
        for entry in reference["pages"]:
            entry["file"] = "reference/" + entry["file"]
        spec = {"version": 1, "source_type": "OCI_USAGE_API", "scope": "tenancy",
                "day": day.isoformat(), "tenant_id": reader.tenancy, "account_hash": reader.account_hash,
                "query_type": "COST", "granularity": "DAILY", "groups": GROUPS,
                "data_kind": "partial", "sdk_version": reader.oci.__version__,
                "collected_at": utc_now(), "home_region": reader.home_region,
                "pages": detailed["pages"], "reference_pages": reference["pages"]}
        # Descritor publicado por último: captura interrompida não é importável.
        (capture / "capture.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
        return {"status": "captured", "capture": str(capture), "day": day.isoformat(),
                "rows": detailed["rows"], "reference_rows": reference["rows"],
                "source_type": "OCI_USAGE_API", "account_hash": reader.account_hash}
    finally:
        if reader.operations:
            (capture / "coverage.json").write_text(json.dumps(reader.coverage(), indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="CloudScope — coletor OCI somente leitura")
    parser.add_argument("--config-file", type=Path, default=Path.home() / ".oci/cloudscope/config")
    parser.add_argument("--profile", default="CLOUDSCOPE_LAB")
    parser.add_argument("--expected-account-hash")
    commands = parser.add_subparsers(dest="command", required=True)
    costs = commands.add_parser("costs")
    costs.add_argument("--scope", choices=["tenancy"], required=True)
    costs.add_argument("--day", type=date.fromisoformat, required=True)
    costs.add_argument("--output", type=Path, default=ROOT / "data/oci-lab/captures")
    finance = commands.add_parser('finance', help='Assinaturas e linhas financeiras OneSubscription, somente leitura')
    finance.add_argument('--scope', choices=['tenancy'], required=True)
    finance.add_argument('--output', type=Path, default=ROOT / 'data/oci-lab/finance/captures')
    status = commands.add_parser("status")
    status.add_argument("--output", type=Path, default=ROOT / "data/oci-lab/connection.local.json")
    reports = commands.add_parser("reports", help="Testar listagem e download limitado dos CSVs, sem importação")
    reports.add_argument("--scope", choices=["tenancy"], required=True)
    reports.add_argument("--output", type=Path, default=ROOT / ".runtime/oci/cost-reports")
    download = commands.add_parser("reports-download", help="Baixar relatórios completos e limitados, sem importação")
    download.add_argument("--scope", choices=["tenancy"], required=True)
    download.add_argument("--max-files", type=int, choices=range(1, 5), default=2)
    download.add_argument("--output", type=Path, default=ROOT / "data/oci-lab/csv-validation/captures")
    inventory = commands.add_parser("inventory", help="Inventário parcial de Compute e volumes, somente leitura")
    inventory.add_argument("--scope", choices=["tenancy"], required=True)
    inventory.add_argument("--regions", nargs="+", default=["home"])
    inventory.add_argument("--output", type=Path, default=ROOT / "data/oci-lab/inventory/captures")
    databases = commands.add_parser("databases", help="Bancos, CDBs e PDBs pelo plano de controle, sem SQL")
    databases.add_argument("--scope", choices=["tenancy"], required=True)
    databases.add_argument("--regions", nargs="+", default=["home"])
    databases.add_argument("--output", type=Path, default=ROOT / "data/oci-lab/databases/captures")
    regional = commands.add_parser("regional", help="Inventário em lotes sequenciais com preservação por região")
    regional.add_argument("--scope", choices=["tenancy"], required=True)
    regional.add_argument("--workspace", type=Path, required=True)
    regional.add_argument("--app-python", type=Path, required=True)
    regional.add_argument("--regions", nargs="+", default=["all"])
    regional.add_argument("--modules", nargs="+", choices=["inventory","databases",'backups'], default=["inventory","databases"])
    regional.add_argument("--batch-size", type=int, choices=range(1,4), default=2)
    regional.add_argument("--refresh-existing", action="store_true")
    regional.add_argument("--resume", type=Path)
    args = parser.parse_args()
    try:
        reader = OCIReader(args.config_file, args.profile)
        if args.expected_account_hash and args.expected_account_hash != reader.account_hash:
            raise ValueError("O perfil aponta para outra conta. Use uma base local separada.")
        if args.command == "costs":
            result = collect(reader, args.day, args.output)
        elif args.command == 'finance':
            from finance_reader import collect_finance
            result = collect_finance(reader, args.output)
        elif args.command == "reports":
            reader.discover()
            result = console_result(test_cost_reports(reader, args.output))
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0 if result["status"] == "passed" else 1
        elif args.command == "reports-download":
            reader.discover()
            result = download_reports(reader, args.output, args.max_files)
        elif args.command == "inventory":
            result = collect_inventory(reader, args.output, args.regions)
        elif args.command == "databases":
            result = collect_databases(reader, args.output, args.regions)
        elif args.command == "regional":
            result = run_regional(reader,args.config_file,args.profile,args.app_python,args.workspace,args.regions,args.modules,args.batch_size,args.refresh_existing,args.resume)
            print(json.dumps(result,ensure_ascii=True,indent=2))
            return 0 if result['status'] in ('completed','completed_with_gaps') else 2
        else:
            reader.discover()
            reader.check_cost_reports()
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(reader.coverage(), indent=2), encoding="utf-8")
            result = {"status": "checked", "home_region": reader.home_region,
                      "subscribed_regions": len(reader.regions), "iam_compartments": len(reader.compartments),
                      "report": str(args.output), "operations": reader.operations}
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps(safe_error(exc), ensure_ascii=True, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
