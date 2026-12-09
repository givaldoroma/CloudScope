"""Auditoria de todas as linhas, inclusive rejeitadas, sem publicar base financeira."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

import duckdb

from .formats import DataError, canonical_headers, csv_reader, inspect_bytes, read_source
from .ingest import import_file, parse_time, stamp, summary

PROFILE = "oci-proprietary-v2"
ROOT = Path(__file__).resolve().parents[2]
MANDATORY = ("lineItem/referenceNo", "lineItem/TenantId", "lineItem/intervalUsageStart",
             "lineItem/intervalUsageEnd", "product/service", "product/compartmentId")


def audit_file(path, output, expected_account_hash=None):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise DataError("Auditoria real deve ficar em data/, fora dos arquivos públicos.")
    if target.exists():
        raise DataError("Pasta de auditoria já existe; escolha outra para preservar a evidência.")
    data = read_source(path)
    inspection = inspect_bytes(data, PROFILE)
    if not inspection["supported"]:
        raise DataError("Cabeçalho não suportado pelo perfil CSV v2.")
    reader = csv_reader(data)
    reader.fieldnames = canonical_headers(reader.fieldnames, PROFILE)
    records, seen, tenants = [], set(), set()
    problems = Counter()
    decimal_totals, integer_totals = {}, defaultdict(int)
    starts, ends = [], []
    with localcontext() as ctx:
        ctx.prec = 70
        for line, raw in enumerate(reader, 2):
            if len(records) >= 100_000:
                raise DataError("Auditoria limitada a 100.000 linhas por arquivo.")
            issues = []
            if None in raw or any(value is None for value in raw.values()):
                raise DataError(f"Quantidade de campos divergente na linha {line}.")
            original = json.dumps(raw, sort_keys=True, ensure_ascii=False)
            raw = {key: value.strip() for key, value in raw.items()}
            for field in MANDATORY:
                if not raw[field]:
                    issues.append("missing:" + field)
            tenant = raw["lineItem/TenantId"]
            tenants.add(tenant)
            if expected_account_hash and hashlib.sha256(tenant.encode()).hexdigest() != expected_account_hash:
                issues.append("account_mismatch")
            key = (tenant, raw["lineItem/referenceNo"])
            if key in seen:
                issues.append("duplicate_reference")
            seen.add(key)
            if raw["lineItem/isCorrection"].lower() != "false" or raw["lineItem/backReferenceNo"]:
                issues.append("correction_not_supported")
            try:
                start = parse_time(raw["lineItem/intervalUsageStart"])
                end = parse_time(raw["lineItem/intervalUsageEnd"])
                if end <= start:
                    issues.append("invalid_interval")
                starts.append(start)
                ends.append(end)
            except DataError:
                issues.append("invalid_interval")
            currency = raw["cost/currencyCode"] or None
            if currency is None:
                issues.append("missing_currency")
            elif not re.fullmatch(r"[A-Z]{3}", currency):
                issues.append("invalid_currency")
            text = raw["cost/myCost"]
            amount = None
            if re.fullmatch(r"-?\d+(?:\.\d{1,18})?", text):
                parsed = Decimal(text)
                if parsed.copy_abs() < Decimal("1e20"):
                    amount = parsed
            if amount is None:
                issues.append("invalid_amount")
            else:
                bucket = currency or "__missing_currency__"
                decimal_totals[bucket] = decimal_totals.get(bucket, Decimal(0)) + amount
                negative = text.startswith("-")
                whole, _, fraction = text.lstrip("-").partition(".")
                integer_totals[bucket] += (-1 if negative else 1) * (int(whole) * 10**18 + int(fraction.ljust(18, "0") or "0"))
            signature = hashlib.sha256(original.encode()).hexdigest()
            problems.update(issues)
            records.append((line, currency, amount, raw["lineItem/referenceNo"], tenant,
                            original, json.dumps(issues), signature))
        if len(tenants) != 1:
            problems["multiple_tenants"] += 1
        if not records:
            problems["empty_file"] += 1
        source_totals = {key: f"{value:.18f}" for key, value in sorted(decimal_totals.items())}
        for key, value in decimal_totals.items():
            if value * 10**18 != integer_totals[key]:
                raise DataError("Somas Decimal e inteira divergentes.")
    target.mkdir(parents=True)
    parquet = target / "audit.parquet"
    with duckdb.connect(":memory:") as connection:
        connection.execute("CREATE TABLE audit (source_line BIGINT, currency VARCHAR, amount DECIMAL(38,18), "
                           "reference_no VARCHAR, tenant_id VARCHAR, raw_record VARCHAR, issues VARCHAR, row_hash VARCHAR)")
        if records:
            connection.executemany("INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?, ?, ?)", records)
        connection.sql("SELECT * FROM audit ORDER BY source_line").write_parquet(str(parquet), compression="zstd")
        back = connection.read_parquet(str(parquet))
        reread = back.order("source_line").fetchall()
        # Verifica cada linha e cada campo preservado, inclusive moeda ausente.
        exact_rows = reread == records
        parquet_totals = {currency or "__missing_currency__": f"{amount:.18f}" for currency, amount in
                          back.filter("amount IS NOT NULL").aggregate("currency, sum(amount)", "currency").fetchall()}
    if not exact_rows or source_totals != parquet_totals:
        raise DataError("Conferência integral CSV/Parquet falhou.")
    result = {"version": 1, "checked_at": stamp(), "status": "passed" if not problems else "blocked",
              "profile": PROFILE, "source_file": str(path.resolve()), "source_sha256": hashlib.sha256(data).hexdigest(),
              "rows": len(records), "error_counts": dict(problems), "totals": source_totals,
              "parquet_totals": parquet_totals, "exact_row_roundtrip": exact_rows,
              "decimal_integer_reconciliation": True, "csv_parquet_totals_match": True,
              "monetary_rows_compared": sum(row[2] is not None for row in records),
              "totals_cover_all_rows": not bool(problems["invalid_amount"]),
              "totals_basis": "Soma literal de cost/myCost por moeda, incluindo correções sem aplicá-las como substituições.",
              "financial_import_ready": not bool(problems),
              "usage_start": min(starts) if starts else None, "usage_end": max(ends) if ends else None,
              "coverage": "only_this_file", "complete_through": None, "financial_store_published": False,
              "note": "Parquet de auditoria preserva linhas rejeitadas; não é base financeira do painel."}
    (target / "audit.local.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def correction_graph(parquets):
    nodes, duplicates = {}, 0
    with duckdb.connect(":memory:") as connection:
        rows = connection.read_parquet([str(path) for path in parquets]).project("tenant_id, reference_no, raw_record").fetchall()
    for tenant, reference, raw in rows:
        key = tenant, reference
        duplicates += key in nodes
        nodes[key] = json.loads(raw)
    found = missing = original_zero = original_nonzero = cycle_count = 0
    children, traced = Counter(), set()
    for (tenant, _), row in nodes.items():
        if row["lineItem/isCorrection"].lower() != "true" and not row["lineItem/backReferenceNo"]:
            continue
        parent = tenant, row["lineItem/backReferenceNo"]
        children[parent] += 1
        if parent in nodes:
            found += 1
            value = nodes[parent]["cost/myCost"]
            try:
                amount = Decimal(value)
                if amount.is_finite():
                    original_zero += amount == 0
                    original_nonzero += amount != 0
            except (InvalidOperation, ValueError):
                pass
        else:
            missing += 1
        visited = set()
        current = (tenant, row["lineItem/referenceNo"])
        while current in nodes and current not in traced:
            if current in visited:
                cycle_count += 1
                break
            visited.add(current)
            back = nodes[current]["lineItem/backReferenceNo"]
            if not back:
                break
            current = tenant, back
        traced.update(visited)
    return {"backreferences_resolved": found, "backreferences_missing": missing,
            "referenced_zero_amount": original_zero, "referenced_nonzero_amount": original_nonzero,
            "references_with_multiple_children": sum(count > 1 for count in children.values()),
            "cycles_detected": cycle_count, "duplicate_references_across_files": duplicates,
            "corrections_applied_to_financial_totals": False,
            "note": "Encontrar a referência não define a regra financeira de substituição ou estorno."}


def audit_capture(capture_path, expected_account_hash=None):
    folder = capture_path.resolve().parent
    if folder.is_relative_to(ROOT) and not folder.is_relative_to(ROOT / "data"):
        raise DataError("Captura real deve ficar em data/, fora dos arquivos públicos.")
    meta = json.loads(capture_path.read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("version") != 1 or meta.get("source_type") != "OCI_COST_REPORT_CAPTURE" or meta.get("scope") != "tenancy":
        raise DataError("Descritor de captura CSV não suportado.")
    account = meta.get("account_hash", "")
    if not isinstance(account, str) or not re.fullmatch("[a-f0-9]{64}", account) or expected_account_hash and account != expected_account_hash:
        raise DataError("Captura pertence a outra conta ou não identifica a conta.")
    entries = meta.get("files", [])
    if not isinstance(entries, list) or not 1 <= len(entries) <= 4 or any(not isinstance(entry, dict) for entry in entries):
        raise DataError("Captura exige entre um e quatro arquivos completos.")
    names = [entry.get("file", "") for entry in entries]
    if any(not isinstance(name, str) for name in names) or len(names) != len(set(names)) or any(not re.fullmatch(r"report-\d{2}\.csv\.gz", name) for name in names):
        raise DataError("Nomes de arquivos inválidos ou repetidos na captura.")
    # Confere todos os hashes e caminhos antes de iniciar a auditoria de qualquer arquivo.
    sources = []
    for entry in entries:
        source = (folder / entry["file"]).resolve()
        if not source.is_relative_to(folder) or source.stat().st_size > 8 * 1024 * 1024:
            raise DataError("Arquivo fora da captura ou acima do limite comprimido.")
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry.get("sha256"):
            raise DataError("Hash comprimido divergente; arquivo alterado após a coleta.")
        sources.append(source)
    output = folder / "validation"
    if output.exists():
        raise DataError("Esta captura já tem uma auditoria. Preserve a evidência e faça uma nova captura.")
    results = []
    for index, source in enumerate(sources):
        destination = output / f"file-{index:02d}"
        result = audit_file(source, destination, account)
        store = destination / "financial-test-store"
        if result["status"] == "blocked":
            try:
                import_file(source, store, source_id="oci-csv-validation", kind="partial", profile=PROFILE)
            except DataError as exc:
                result["import_test"] = {"status": "rejected", "reason": str(exc),
                                         "manifest_published": (store / "manifest.json").exists()}
                if result["import_test"]["manifest_published"]:
                    raise DataError("Importador publicou um arquivo rejeitado na auditoria.")
            else:
                raise DataError("Auditoria e importador discordaram sobre um arquivo bloqueado.")
        else:
            imported = import_file(source, store, source_id="oci-csv-validation", kind="partial", profile=PROFILE)
            actual = summary(store)
            if actual["totals"] != result["totals"] or actual["rows"] != result["rows"]:
                raise DataError("Totais ou contagens da base financeira divergiram da auditoria independente.")
            before = (store / "manifest.json").read_bytes()
            repeated = import_file(source, store, source_id="oci-csv-validation", kind="partial", profile=PROFILE)
            if repeated["status"] != "already_imported" or (store / "manifest.json").read_bytes() != before:
                raise DataError("Reimportação alterou a base de teste.")
            result["import_test"] = {"status": imported["status"], "totals_match": True,
                                     "rows_match": True, "repeat_without_duplicates": True}
        (destination / "audit.local.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        results.append(result)
    graph = correction_graph([output / f"file-{i:02d}/audit.parquet" for i in range(len(results))])
    report = {"checked_at": stamp(), "status": "passed" if all(item["status"] == "passed" for item in results) else "blocked",
              "capture": str(capture_path.resolve()), "account_hash": account,
              "files": len(results), "files_passed": sum(item["status"] == "passed" for item in results),
              "files_blocked": sum(item["status"] == "blocked" for item in results),
              "results": results, "complete_tenancy": False,
              "correction_analysis": graph,
              "note": "Conferência dos arquivos selecionados; não é reconciliação com fatura ou Cost Analysis."}
    path = output / "validation.local.json"
    report["report"] = str(path)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
