"""Snapshots de inventário isolados dos custos, com escopo e falhas explícitos."""

import hashlib
import json
import os
import re
import uuid
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

import duckdb

from .formats import DataError
from .ingest import parse_time, stamp, writer_lock
from .regional import REGIONAL_PROFILES, decorate_view

ROOT = Path(__file__).resolve().parents[2]
PROFILE = "oci-inventory-v1"
TYPES = ("Instance", "Volume", "BootVolume")
COLUMNS = ("resource_id", "resource_type", "display_name", "region", "compartment_id", "compartment_name",
           "state", "availability_domain", "time_created", "shape", "ocpus", "memory_gbs", "size_gbs",
           "detail_status", "source")
SCHEMA = ", ".join(f"{name} {'BIGINT' if name == 'size_gbs' else 'VARCHAR'}" for name in COLUMNS)


def account_for_cost_store(store):
    path = store / "manifest.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("account_hash"):
        return data["account_hash"]
    if not isinstance(data.get("tenant_id"), str):
        raise DataError("A base de custos não identifica a conta.")
    return hashlib.sha256(data["tenant_id"].encode()).hexdigest()


def operations_summary(operations, allowed=None, max_operations=1100):
    counts, returned = Counter(), Counter()
    allowed = allowed or {"ListRegionSubscriptions", "ListCompartments", "SearchResources", "GetInstance", "GetVolume", "GetBootVolume"}
    if not isinstance(operations, list) or len(operations) > max_operations:
        raise DataError("Operações de inventário inválidas.")
    for item in operations:
        if item.get("operation") not in allowed or item.get("status") not in ("passed", "failed"):
            raise DataError("Operação não permitida no inventário.")
        code = item.get("code")
        if code is not None and (not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,80}", code)):
            raise DataError("Código de diagnóstico inválido.")
        region = item.get("region")
        if not isinstance(region, str) or not re.fullmatch(r"[a-z0-9-]{1,64}", region):
            raise DataError("Região de diagnóstico inválida.")
        status = item.get("http_status")
        key = item["operation"], region, item["status"], status if isinstance(status, int) else None, code
        counts[key] += 1
        returned[key] += item.get("returned", 0) if isinstance(item.get("returned", 0), int) else 0
    return [{"operation": key[0], "region": key[1], "status": key[2], "http_status": key[3],
             "code": key[4], "calls": count, "returned": returned[key]} for key, count in counts.items()]


def validate_records(rows, meta):
    if not isinstance(rows, list) or len(rows) > 1000 or len(rows) != meta.get("rows"):
        raise DataError("Contagem ou limite de recursos inválido.")
    regions, seen = set(meta["selected_regions"]), set()
    result = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(COLUMNS):
            raise DataError("Campos inesperados no inventário; somente metadados autorizados são aceitos.")
        if row["resource_type"] not in TYPES or row["region"] not in regions:
            raise DataError("Recurso fora do tipo ou da região consultada.")
        for name in COLUMNS:
            value = row[name]
            if name == "size_gbs":
                if value is not None and (type(value) is not int or not 0 <= value <= 1_000_000):
                    raise DataError("Capacidade do volume inválida.")
            elif value is not None and (not isinstance(value, str) or len(value) > 2048):
                raise DataError("Metadado de recurso inválido.")
        if not row["resource_id"] or not row["compartment_id"]:
            raise DataError("Identificador de recurso ou compartimento ausente.")
        if row["detail_status"] not in ("passed", "failed"):
            raise DataError("Estado da consulta de detalhe inválido.")
        expected_source = "OCI_COMPUTE" if row["resource_type"] == "Instance" else "OCI_BLOCK_STORAGE"
        if row["source"] != (expected_source if row["detail_status"] == "passed" else "OCI_RESOURCE_SEARCH"):
            raise DataError("Origem não corresponde à consulta efetivamente concluída.")
        if row["detail_status"] == "failed" and any(row[field] is not None for field in ("shape", "ocpus", "memory_gbs", "size_gbs")):
            raise DataError("Capacidade não confirmada deve permanecer ausente.")
        if row["time_created"]:
            parse_time(row["time_created"])
        for name in ("ocpus", "memory_gbs"):
            if row[name] is not None:
                try:
                    value = Decimal(row[name])
                    if not value.is_finite() or not 0 <= value <= 1_000_000:
                        raise InvalidOperation
                except InvalidOperation as exc:
                    raise DataError("Capacidade de Compute inválida.") from exc
        key = row["region"], row["resource_id"]
        if key in seen:
            raise DataError("Recurso repetido no snapshot.")
        seen.add(key)
        result.append(row)
    return result


def import_inventory(capture, store, expected_account_hash=None):
    meta_path, data_path = capture / "capture.json", capture / "resources.json"
    if meta_path.stat().st_size > 1024 * 1024 or data_path.stat().st_size > 8 * 1024 * 1024:
        raise DataError("Captura de inventário excede os limites.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("version") != 1 or meta.get("source_type") != "OCI_INVENTORY" or meta.get("data_kind") not in ("partial", "synthetic"):
        raise DataError("Formato de inventário incompatível.")
    if meta["data_kind"] != "synthetic":
        for path in (capture.resolve(), store.resolve()):
            if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / "data"):
                raise DataError("Inventário real deve ficar em data/, fora dos arquivos públicos.")
    account = meta.get("account_hash", "")
    if not isinstance(account, str) or not re.fullmatch(r"[a-f0-9]{64}", account) or expected_account_hash and account != expected_account_hash:
        raise DataError("Inventário de outra conta ou conta não identificada.")
    regions = meta.get("selected_regions")
    if not isinstance(regions, list) or not regions or len(regions) != len(set(regions)) or any(not isinstance(r, str) or not re.fullmatch(r"[a-z0-9-]{1,64}", r) for r in regions):
        raise DataError("Regiões selecionadas inválidas.")
    parse_time(meta["collected_at"])
    if type(meta.get("search_complete")) is not bool:
        raise DataError("Resultado de paginação Search ausente.")
    raw = data_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != meta.get("sha256") or meta.get("data_file") != "resources.json":
        raise DataError("Captura alterada ou arquivo de recursos inválido.")
    records = validate_records(json.loads(raw), meta)
    ops = operations_summary(meta.get("operations"))
    proof = {(item["operation"], item["region"], item.get("resource_id"), item["status"]) for item in meta["operations"]}
    for row in records:
        operation = {"Instance": "GetInstance", "Volume": "GetVolume", "BootVolume": "GetBootVolume"}[row["resource_type"]]
        if (operation, row["region"], row["resource_id"], row["detail_status"]) not in proof:
            raise DataError("Consulta de detalhe não comprovada para um recurso.")
    searches = [item for item in ops if item["operation"] == "SearchResources"]
    passed_regions = {item["region"] for item in searches if item["status"] == "passed"}
    if meta["search_complete"] and (passed_regions != set(regions) or any(item["status"] == "failed" for item in searches)):
        raise DataError("Busca não comprovada para todas as regiões selecionadas.")
    for region in passed_regions:
        expected_count = sum(row["region"] == region for row in records)
        if sum(item["returned"] for item in searches if item["region"] == region and item["status"] == "passed") != expected_count:
            raise DataError("Contagem da busca difere dos recursos preservados na captura.")
    capture_hash = hashlib.sha256(meta_path.read_bytes() + raw).hexdigest()
    with writer_lock(store):
        manifest_path = store / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
        attempt_path = store / "last-attempt.json"
        previous_attempt = json.loads(attempt_path.read_text(encoding="utf-8")) if attempt_path.exists() else None
        for previous in (manifest, previous_attempt):
            if previous and (previous.get("account_hash") != account or previous.get("kind") != meta["data_kind"]):
                raise DataError("Base de inventário vinculada a outra conta ou tipo.")
        if manifest and manifest.get("regional_mode"):
            raise DataError("Base regional consolidada: use OCI-RegionalSync.ps1 para atualizar sem perder regiões.")
        if manifest and manifest.get("profile") != PROFILE:
            raise DataError("Base selecionada não é de inventário.")
        if manifest and parse_time(meta["collected_at"]) < parse_time(manifest["current"]["collected_at"]):
            raise DataError("Captura anterior ao snapshot ativo. Preserve o histórico sem substituir dados mais novos.")
        attempt = {"account_hash": account, "kind": meta["data_kind"], "checked_at": meta["collected_at"],
                   "status": "pending" if meta["search_complete"] else "failed", "regions": regions, "operations": ops}
        def save_attempt():
            pending_attempt = store / (".attempt-" + uuid.uuid4().hex + ".tmp")
            pending_attempt.write_text(json.dumps(attempt, ensure_ascii=False), encoding="utf-8")
            os.replace(pending_attempt, attempt_path)
        save_attempt()
        if not meta["search_complete"]:
            return {"status": "retained_previous" if manifest else "diagnostic_only", "published": False,
                    "attempt": str(attempt_path), "rows": None}
        if manifest and any(item["capture_hash"] == capture_hash for item in manifest["snapshots"]):
            attempt["status"] = "passed"
            save_attempt()
            return {"status": "already_imported", "published": True, "rows": manifest["current"]["rows"]}
        identity = uuid.uuid4().hex
        pending = store / f".pending-{identity}.parquet"
        try:
            with duckdb.connect(":memory:") as connection:
                connection.execute(f"CREATE TABLE resources ({SCHEMA})")
                if records:
                    connection.execute("BEGIN")
                    connection.executemany("INSERT INTO resources VALUES (" + ",".join("?" for _ in COLUMNS) + ")",
                                           [[row[key] for key in COLUMNS] for row in records])
                    connection.execute("COMMIT")
                connection.sql("SELECT * FROM resources ORDER BY region, resource_id").write_parquet(str(pending), compression="zstd")
                actual = connection.read_parquet(str(pending)).order("region, resource_id").fetchall()
                expected = [tuple(row[key] for key in COLUMNS) for row in sorted(records, key=lambda row: (row["region"], row["resource_id"]))]
                if actual != expected:
                    raise DataError("Reconciliação integral do inventário com Parquet falhou.")
            relative = f"parquet/{identity}.parquet"
            (store / "parquet").mkdir(exist_ok=True)
            os.replace(pending, store / relative)
            snapshot = {"capture_hash": capture_hash, "parquet": relative, "rows": len(records),
                        "collected_at": meta["collected_at"], "regions": regions, "operations": ops,
                        "detail_failures": sum(row["detail_status"] == "failed" for row in records)}
            if manifest is None:
                manifest = {"version": 1, "profile": PROFILE, "account_hash": account, "kind": meta["data_kind"], "snapshots": []}
            manifest["snapshots"].append(snapshot)
            manifest["current"] = snapshot
            manifest["updated_at"] = stamp()
            pending_manifest = store / f".manifest-{identity}.tmp"
            pending_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(pending_manifest, manifest_path)
            attempt["status"] = "passed"
            save_attempt()
        finally:
            pending.unlink(missing_ok=True)
    return {"status": "imported", "published": True, "rows": len(records), "detail_failures": snapshot["detail_failures"],
            "regions": regions, "complete_tenancy": False}


def inventory_dashboard(store, *, expected_account_hash=None, resource_type=None, region=None,
                        compartment=None, state=None, q="", page=1, page_size=20):
    if page < 1 or not 1 <= page_size <= 100:
        raise DataError("Paginação de inventário inválida.")
    manifest_path, attempt_path = store / "manifest.json", store / "last-attempt.json"
    attempt = json.loads(attempt_path.read_text(encoding="utf-8")) if attempt_path.exists() else None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    for item in (manifest, attempt):
        if item and expected_account_hash and item.get("account_hash") != expected_account_hash:
            raise DataError("Inventário e custos pertencem a contas diferentes.")
    public_attempt = {key: attempt[key] for key in ("status", "checked_at", "regions", "operations")} if attempt else None
    if not manifest:
        return decorate_view({"status": "failed" if attempt and attempt["status"] != "passed" else "no_data", "metadata": None,
                "last_attempt": public_attempt, "summary": None, "options": None, "records": [],
                "pagination": {"page": 1, "page_size": page_size, "total": None, "pages": 0}}, attempt=attempt, selected_region=region)
    if manifest.get("version") != 1 or manifest.get("profile") not in (PROFILE,REGIONAL_PROFILES[PROFILE]):
        raise DataError("Manifesto de inventário inválido.")
    current = manifest["current"]
    path = (store / current["parquet"]).resolve()
    if not path.is_relative_to(store.resolve()) or not path.is_file():
        raise DataError("Parquet de inventário ausente ou fora da base.")
    with duckdb.connect(":memory:") as connection:
        connection.read_parquet(str(path)).create_view("resources")
        options = {"regions": current["regions"], "types": list(TYPES),
                   "states": [row[0] for row in connection.sql("SELECT DISTINCT state FROM resources WHERE state IS NOT NULL ORDER BY 1").fetchall()],
                   "compartments": [{"id": row[0], "name": row[1]} for row in connection.sql("SELECT DISTINCT compartment_id, compartment_name FROM resources ORDER BY 2, 1").fetchall()]}
        clauses, args = [], []
        for field, value in (("resource_type", resource_type), ("region", region), ("compartment_id", compartment), ("state", state)):
            if value:
                clauses.append(field + " = ?")
                args.append(value)
        if q.strip():
            clauses.append("contains(lower(concat_ws(' ', resource_id, display_name, compartment_name, shape)), lower(?))")
            args.append(q.strip())
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        count, verified, instances, volumes = connection.execute("SELECT count(*), count(*) FILTER (WHERE detail_status='passed'), "
            "count(*) FILTER (WHERE resource_type='Instance'), count(*) FILTER (WHERE resource_type IN ('Volume','BootVolume')) FROM resources" + where, args).fetchone()
        pages = (count + page_size - 1) // page_size
        selected_page = min(page, max(pages, 1))
        cursor = connection.execute("SELECT * FROM resources" + where + " ORDER BY display_name NULLS LAST, region, resource_id LIMIT ? OFFSET ?",
                                    [*args, page_size, (selected_page - 1) * page_size])
        names = [column[0] for column in cursor.description]
        records = [dict(zip(names, row)) for row in cursor.fetchall()]
    return decorate_view({"status": "available" if count else "no_matches" if any((resource_type, region, compartment, state, q.strip())) else "empty_index",
            "metadata": {"profile": manifest['profile'], "kind": manifest["kind"], "collected_at": current["collected_at"],
                         "version": hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest(),
                         "regions": current["regions"], "resource_types": list(TYPES), "complete_tenancy": False,
                         "source": "OCI Resource Search + APIs Compute/Block Volume", "operations": current["operations"],
                         "detail_failures": current["detail_failures"], "coverage": "accessible_indexed_resources_in_selected_regions"},
            "last_attempt": public_attempt, "options": options,
            "summary": {"observed": count, "verified": verified, "instances": instances, "volumes": volumes},
            "records": records, "pagination": {"page": selected_page, "page_size": page_size, "total": count, "pages": pages}}, current, attempt, region)
