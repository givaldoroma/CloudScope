"""Snapshot Cost Analysis JSON → Decimal → Parquet; uma revisão ativa por dia."""

import hashlib
import json
import os
import re
import shutil
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

import duckdb

from .formats import DataError, MAX_BYTES
from .ingest import COLUMNS, SCHEMA, load_manifest, parse_time, stamp, writer_lock

PROFILE = "oci-usage-api-v1"
GROUPS = ["service", "region", "compartmentId"]
QUANTUM = Decimal("0.000000000000000001")


def amount(value):
    if value is None or isinstance(value, bool):
        raise DataError("Custo ausente ou inválido na resposta OCI; não será presumido zero.")
    try:
        with localcontext() as ctx:
            ctx.prec = 60
            number = Decimal(str(value))
            if not number.is_finite() or number.copy_abs() >= Decimal("1e20"):
                raise DataError("Custo fora da precisão suportada.")
            precise = number.quantize(QUANTUM)
            if precise != number:
                raise DataError("A fonte excede 18 casas decimais; importação recusada sem arredondamento.")
            return precise
    except InvalidOperation as exc:
        raise DataError("Custo inválido na resposta OCI.") from exc


def totals(rows):
    result = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for row in rows:
            currency = row["currency"]
            result[currency] = result.get(currency, Decimal(0)) + row["amount"]
    return {key: f"{value:.18f}" for key, value in sorted(result.items())}


def read_pages(capture, entries, expected_groups):
    if not isinstance(entries, list) or not entries or len(entries) > 100:
        raise DataError("Lista de páginas da captura inválida.")
    rows, bytes_read = [], 0
    seen = set()
    for entry in entries:
        path = (capture / entry["file"]).resolve()
        if not path.is_relative_to(capture.resolve()) or not path.is_file() or str(path) in seen:
            raise DataError("Página ausente, repetida ou fora da captura.")
        seen.add(str(path))
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        bytes_read += len(raw)
        if bytes_read > MAX_BYTES:
            raise DataError("Captura excedeu 32 MiB.")
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise DataError("A integridade da captura não confere.")
        payload = json.loads(raw, parse_float=Decimal)
        if payload.get("groupBy") != expected_groups or not isinstance(payload.get("items"), list):
            raise DataError("Agrupamento ou esquema da resposta diferente do esperado.")
        if len(payload["items"]) != entry["rows"]:
            raise DataError("Contagem da página não confere.")
        rows.extend(payload["items"])
        if len(rows) > 100_000:
            raise DataError("Captura excedeu 100.000 agrupamentos.")
    return rows


def parse_capture(capture):
    try:
        meta = json.loads((capture / "capture.json").read_text(encoding="utf-8-sig"))
        if (meta.get("version") != 1 or meta.get("source_type") != "OCI_USAGE_API"
                or meta.get("scope") != "tenancy" or meta.get("query_type") != "COST"
                or meta.get("granularity") != "DAILY" or meta.get("groups") != GROUPS
                or meta.get("data_kind") != "partial"):
            raise DataError("Contrato da captura OCI não suportado.")
        if not isinstance(meta.get("tenant_id"), str) or not meta["tenant_id"].startswith("ocid1.tenancy."):
            raise DataError("Origem da captura ausente ou inválida.")
        if hashlib.sha256(meta["tenant_id"].encode()).hexdigest() != meta["account_hash"]:
            raise DataError("Identificação da origem não confere.")
        day = date.fromisoformat(meta["day"])
        if day >= datetime.now(timezone.utc).date():
            raise DataError("A captura diária deve pertencer a um dia UTC anterior ao atual.")
        parse_time(meta["collected_at"])
        start = datetime.combine(day, datetime.min.time(), timezone.utc)
        end = start + timedelta(days=1)
        source_rows = read_pages(capture, meta["pages"], GROUPS)
        reference_rows = read_pages(capture, meta["reference_pages"], ["service"])
        coverage = json.loads((capture / "coverage.json").read_text(encoding="utf-8"))
        if coverage.get("account_hash") != meta["account_hash"]:
            raise DataError("Cobertura pertence a outra origem.")
        names = {item["id"]: item.get("name") for item in coverage.get("compartments", [])}
        names[meta["tenant_id"]] = "Raiz"
        rows, references, keys = [], [], set()
        for raw in source_rows:
            if raw.get("isForecast") is not False and raw.get("isForecast") is not None:
                raise DataError("Previsões não fazem parte da captura observada.")
            usage_start = parse_time(raw["timeUsageStarted"])
            usage_end = parse_time(raw["timeUsageEnded"])
            if not start <= datetime.fromisoformat(usage_start) < datetime.fromisoformat(usage_end) <= end:
                raise DataError("Intervalo da linha fora do dia consultado.")
            currency = raw.get("currency")
            if not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency):
                raise DataError("Moeda ausente ou inválida; sem conversão cambial.")
            service = raw.get("service")
            if not isinstance(service, str) or not service.strip():
                raise DataError("Serviço ausente no agrupamento.")
            compartment = raw.get("compartmentId") or None
            region = raw.get("region") or None
            key = [usage_start, usage_end, service, region, compartment, currency]
            serialized_key = json.dumps(key, ensure_ascii=False, separators=(",", ":"))
            if serialized_key in keys:
                raise DataError("Agrupamento repetido na resposta; soma duplicada impedida.")
            keys.add(serialized_key)
            rows.append({"reference_no": "usage-api:" + hashlib.sha256(serialized_key.encode()).hexdigest(),
                "tenant_id": meta["tenant_id"], "usage_start": usage_start, "usage_end": usage_end,
                "service": service, "compartment_id": compartment,
                "compartment_name": names.get(compartment), "region": region, "resource_id": None,
                "currency": currency, "amount": amount(raw.get("computedAmount"))})
        for raw in reference_rows:
            if raw.get("isForecast") is not False and raw.get("isForecast") is not None:
                raise DataError("Referência de reconciliação contém previsão.")
            ref_start = datetime.fromisoformat(parse_time(raw["timeUsageStarted"]))
            ref_end = datetime.fromisoformat(parse_time(raw["timeUsageEnded"]))
            if not start <= ref_start < ref_end <= end:
                raise DataError("Período da consulta de referência não confere.")
            currency = raw.get("currency")
            if not isinstance(currency, str) or not re.fullmatch("[A-Z]{3}", currency):
                raise DataError("Moeda inválida na consulta de referência.")
            references.append({"currency": currency, "amount": amount(raw.get("computedAmount"))})
        if not rows:
            raise DataError("Consulta sem registros; a base anterior será preservada e nenhum zero será presumido.")
        source_totals = totals(rows)
        if source_totals != totals(references):
            raise DataError("Totais por agrupamento diferem da consulta de referência por serviço. Base anterior preservada.")
        rows.sort(key=lambda row: row["reference_no"])
        canonical = [{**row, "amount": f"{row['amount']:.18f}"} for row in rows]
        fact_hash = hashlib.sha256(json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        return meta, rows, source_totals, fact_hash, coverage
    except (KeyError, TypeError, json.JSONDecodeError, OSError, ValueError) as exc:
        if isinstance(exc, DataError):
            raise
        raise DataError("Captura incompleta ou inválida; verifique a coleta sem editar os arquivos recebidos.") from exc


def import_snapshot(capture: Path, store: Path):
    repository = Path(__file__).resolve().parents[2]
    resolved_store = store.resolve()
    if resolved_store.is_relative_to(repository) and not resolved_store.is_relative_to(repository / "data"):
        raise DataError("Snapshots reais devem ficar em data/ ou fora do repositório, nunca nos arquivos públicos.")
    meta, rows, expected, fact_hash, coverage = parse_capture(capture)
    now = stamp()
    source_id = "oci-usage-api:" + meta["account_hash"][:16]
    with writer_lock(store):
        manifest = load_manifest(store)
        if manifest is not None and (manifest["profile"] != PROFILE or manifest["tenant_id"] != meta["tenant_id"]
                                     or manifest["source_id"] != source_id or manifest["data_kind"] != "partial"):
            raise DataError("Base vinculada a outra origem/formato. Use uma pasta separada para o SDK.")
        if manifest is None:
            manifest = {"version": 1, "profile": PROFILE, "source_type": "OCI_USAGE_API",
                        "precision_scale": 18, "fact_grain": "DAILY_SERVICE_REGION_COMPARTMENT",
                        "source_id": source_id, "tenant_id": meta["tenant_id"], "account_hash": meta["account_hash"],
                        "data_kind": "partial", "imports": []}
        active = [entry for entry in manifest["imports"] if entry.get("active", True)]
        current = next((entry for entry in active if entry["day"] == meta["day"]), None)
        if current and current["sha256"] == fact_hash:
            return {"status": "already_current", "day": meta["day"], "rows": len(rows),
                    "totals": expected, "reconciliation": "exact", "new_revision": False}
        for row in rows:
            row.update(data_kind="partial", source_id=source_id, import_hash=fact_hash,
                       row_hash=hashlib.sha256((row["reference_no"] + str(row["amount"])).encode()).hexdigest(),
                       imported_at=now, source_file_modified_at=meta["collected_at"])
        temporary = store / (".pending-" + uuid.uuid4().hex + ".parquet")
        manifest_temp = store / (".manifest-" + uuid.uuid4().hex + ".tmp")
        try:
            with duckdb.connect(":memory:") as connection:
                connection.execute("CREATE TABLE pending (" + SCHEMA.replace("DECIMAL(28,8)", "DECIMAL(38,18)") + ")")
                connection.executemany("INSERT INTO pending VALUES (" + ",".join("?" for _ in COLUMNS) + ")",
                                       [[row[key] for key in COLUMNS] for row in rows])
                connection.sql("SELECT * FROM pending").write_parquet(str(temporary), compression="zstd")
                readback = connection.read_parquet(str(temporary))
                actual = {currency: f"{value:.18f}" for currency, value in
                          readback.aggregate("currency, sum(amount)", "currency").fetchall()}
                if readback.count("*").fetchall()[0][0] != len(rows) or actual != expected:
                    raise DataError("Reconciliação da captura/Parquet falhou. Base anterior preservada.")
            revision = uuid.uuid4().hex
            relative = "parquet/" + fact_hash + "-" + revision + ".parquet"
            (store / "parquet").mkdir(exist_ok=True)
            os.replace(temporary, store / relative)
            raw_relative = "raw/" + fact_hash + "-" + revision
            raw_target = store / raw_relative
            raw_target.mkdir(parents=True, exist_ok=False)
            for name in ["capture.json", "coverage.json"] + [item["file"] for item in meta["pages"] + meta["reference_pages"]]:
                source = (capture / name).resolve()
                if not source.is_relative_to(capture.resolve()):
                    raise DataError("Arquivo bruto fora da captura.")
                destination = raw_target / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
            if current:
                current["active"] = False
                current["superseded_at"] = now
            manifest["imports"].append({"sha256": fact_hash, "active": True, "day": meta["day"],
                "parquet": relative, "raw": raw_relative, "source_rows": len(rows),
                "source_totals": expected, "imported_at": now, "collected_at": meta["collected_at"],
                "reconciliation": "exact", "reference_query": "service"})
            manifest["updated_at"] = now
            manifest["connection"] = {"home_region": coverage.get("home_region"), "checked_at": coverage.get("checked_at", meta["collected_at"]),
                "subscribed_regions": coverage.get("subscribed_regions", []),
                "operations": coverage.get("operations", []),
                "iam_compartment_count": len(coverage.get("compartments", [])) if any(
                    item.get("operation") == "ListCompartments" and item.get("status") == "passed"
                    for item in coverage.get("operations", [])) else None}
            manifest_temp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            os.replace(manifest_temp, store / "manifest.json")
        finally:
            temporary.unlink(missing_ok=True)
            manifest_temp.unlink(missing_ok=True)
    return {"status": "imported", "day": meta["day"], "rows": len(rows), "totals": expected,
            "reconciliation": "exact", "new_revision": current is not None}
