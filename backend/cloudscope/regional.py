"""Catálogos regionais: preserva folhas validadas e publica uma visão consolidada."""

import hashlib
import json
import os
import re
import uuid
from pathlib import Path

import duckdb

from .formats import DataError
from .ingest import stamp, writer_lock

ROOT = Path(__file__).resolve().parents[2]
PROFILES = {"inventory": "oci-inventory-v1", "databases": "oci-databases-v1", "backups":"oci-backups-v1"}
REGIONAL_PROFILES = {profile: profile.replace('-v1','-regional-v1') for profile in PROFILES.values()}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / (".regional-" + uuid.uuid4().hex + ".tmp")
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def module_store(workspace, module):
    if module not in PROFILES:
        raise DataError("Módulo regional inválido.")
    return workspace.parent / module


def region_leaf(store, region):
    if not isinstance(region, str) or not re.fullmatch(r"[a-z0-9-]{1,64}", region):
        raise DataError("Nome regional inválido.")
    return store / "regions" / region


def safe_parquet(store, relative):
    path = (store / relative).resolve()
    if not path.is_relative_to(store.resolve()) or not path.is_file():
        raise DataError("Parquet regional ausente ou fora da base.")
    return path


def check_identity(data, index):
    if data and (data.get("account_hash") != index["account_hash"] or data.get("kind") != index["kind"]):
        raise DataError("Catálogo regional pertence a outra conta ou tipo.")


def seed_legacy(store, index):
    """Copia/split o snapshot legado; nunca apaga nem move os arquivos anteriores."""
    manifest = read_json(store / "manifest.json")
    if not manifest or manifest.get("regional_mode"):
        return
    check_identity(manifest, index)
    if manifest.get("profile") != index["profile"]:
        raise DataError("Perfil legado incompatível com o catálogo regional.")
    original = (store / "manifest.json").read_bytes()
    archive = store / "history" / ("legacy-" + hashlib.sha256(original).hexdigest() + ".json")
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        temporary = archive.with_suffix('.tmp')
        temporary.write_bytes(original)
        os.replace(temporary, archive)
    current = manifest["current"]
    source = safe_parquet(store, current["parquet"])
    with duckdb.connect(":memory:") as connection:
        connection.read_parquet(str(source)).create_view("source")
        count = connection.sql("SELECT count(*) FROM source").fetchall()[0][0]
        actual_regions = {row[0] for row in connection.sql("SELECT DISTINCT region FROM source").fetchall()}
        if count != current["rows"] or not actual_regions.issubset(set(current["regions"])):
            raise DataError("Snapshot legado diverge de suas contagens ou regiões.")
    for region in current["regions"]:
        leaf = region_leaf(store, region)
        if (leaf / "manifest.json").exists():
            continue
        with writer_lock(leaf), duckdb.connect(":memory:") as connection:
            connection.read_parquet(str(source)).create_view("legacy")
            connection.execute("CREATE TABLE selected AS SELECT * FROM legacy WHERE region=?", [region])
            rows, failures = connection.sql("SELECT count(*), count(*) FILTER(WHERE detail_status='failed') FROM selected").fetchall()[0]
            identifier = uuid.uuid4().hex
            relative = f"parquet/{identifier}.parquet"
            (leaf / "parquet").mkdir(exist_ok=True)
            connection.sql("SELECT * FROM selected").write_parquet(str(leaf / relative), compression="zstd")
            snapshot = {**current, "parquet": relative, "regions": [region], "rows": rows, "detail_failures": failures,
                        "capture_hash": hashlib.sha256((current["capture_hash"] + region).encode()).hexdigest(),
                        "operations": [item for item in current["operations"] if item["region"] == region],
                        "migrated_from": current["capture_hash"]}
            atomic_json(leaf / "manifest.json", {"version": 1, "profile": index["profile"], "account_hash": index["account_hash"],
                        "kind": index["kind"], "snapshots": [snapshot], "current": snapshot, "updated_at": manifest["updated_at"]})
            atomic_json(leaf / "last-attempt.json", {"account_hash": index["account_hash"], "kind": index["kind"], "checked_at": current["collected_at"],
                        "status": "passed", "regions": [region], "operations": snapshot["operations"]})


def coverage(store, index):
    result = []
    for region in index["regions"]:
        leaf = region_leaf(store, region)
        manifest, attempt = read_json(leaf / "manifest.json"), read_json(leaf / "last-attempt.json")
        check_identity(manifest, index); check_identity(attempt, index)
        current = manifest["current"] if manifest else None
        latest_ops = attempt.get("operations", []) if attempt else []
        errors = [item for item in latest_ops if item["status"] == "failed"]
        denied = any(item.get("http_status") == 403 for item in errors)
        if attempt and attempt["status"] != "passed":
            status = "retained" if current else "pending" if attempt["status"] == "pending" else "denied" if denied else "failed"
        elif current:
            status = "empty" if current["rows"] == 0 else "partial" if current["detail_failures"] or errors else "data"
        else:
            status = "not_queried"
        result.append({"region": region, "status": status, "snapshot_available": current is not None,
                       "rows": current["rows"] if current else None,
                       "verified": current["rows"] - current["detail_failures"] if current else None,
                       "collected_at": current["collected_at"] if current else None,
                       "attempted_at": attempt.get("checked_at") if attempt else None,
                       "last_attempt_status": attempt.get("status") if attempt else None,
                       "last_attempt_denied": denied,
                       "errors": [{key: item.get(key) for key in ("operation", "http_status", "code")} for item in errors]})
    return result


def publish(store):
    index = read_json(store / "regional-index.json")
    if not index:
        raise DataError("Catálogo regional não foi preparado.")
    with writer_lock(store):
        previous = read_json(store / "manifest.json")
        check_identity(previous, index)
        if previous and previous.get('profile') not in (index['profile'],REGIONAL_PROFILES[index['profile']]):
            raise DataError('Perfil raiz incompatível com o catálogo regional.')
        matrix = coverage(store, index)
        sources, paths, operations, signatures = [], [], [], []
        for entry in matrix:
            leaf = region_leaf(store, entry["region"])
            attempt = read_json(leaf / "last-attempt.json")
            if attempt:
                operations.extend(attempt.get("operations", []))
            if not entry["snapshot_available"]:
                continue
            manifest = read_json(leaf / "manifest.json")
            current = manifest["current"]
            if manifest.get("profile") != index["profile"] or current["regions"] != [entry["region"]] or not 0 <= current["rows"] <= 1000:
                raise DataError("Folha regional fora do perfil, região ou limite.")
            path = safe_parquet(leaf, current["parquet"])
            with duckdb.connect(":memory:") as connection:
                connection.read_parquet(str(path)).create_view("checked")
                count, wrong = connection.execute("SELECT count(*), count(*) FILTER(WHERE region IS NULL OR region<>?) FROM checked", [entry["region"]]).fetchone()
                if count != current["rows"] or wrong:
                    raise DataError("Contagem ou região do Parquet diverge do manifesto regional.")
            paths.append(str(path)); sources.append(current)
            signatures.append([entry["region"], current["capture_hash"], hashlib.sha256(path.read_bytes()).hexdigest()])
        attempt = {"account_hash": index["account_hash"], "kind": index["kind"], "checked_at": stamp(), "regions": index["regions"],
                   "status": "passed" if all(row["snapshot_available"] and row["last_attempt_status"] == "passed" for row in matrix) else "partial",
                   "regional_mode": True, "regional_coverage": matrix, "operations": operations}
        atomic_json(store / "coverage.json", {"version": 1, "account_hash": index["account_hash"], "kind": index["kind"], "checked_at": attempt["checked_at"], "regions": matrix})
        if not paths:
            atomic_json(store / "last-attempt.json", attempt)
            return {"published": False, "available_regions": [], "coverage": matrix}
        digest = hashlib.sha256(json.dumps(signatures, sort_keys=True).encode()).hexdigest()
        same_data = previous and previous.get("regional_mode") and previous["current"]["capture_hash"] == digest
        if same_data:
            relative = previous["current"]["parquet"]
            safe_parquet(store, relative)
        else:
            identifier = uuid.uuid4().hex
            relative = f"parquet/{identifier}.parquet"
            pending = store / f".pending-{identifier}.parquet"
            try:
                with duckdb.connect(":memory:") as connection:
                    data = connection.read_parquet(paths)
                    expected = data.order("region, resource_id").fetchall()
                    if len(expected) > 64_000:
                        raise DataError("Limite consolidado de recursos excedido.")
                    data.order("region, resource_id").write_parquet(str(pending), compression="zstd")
                    if connection.read_parquet(str(pending)).order("region, resource_id").fetchall() != expected:
                        raise DataError("Reconciliação da consolidação regional falhou.")
                (store / "parquet").mkdir(exist_ok=True)
                os.replace(pending, store / relative)
            finally:
                pending.unlink(missing_ok=True)
        current = {"capture_hash": digest, "parquet": relative, "rows": sum(item["rows"] for item in sources),
                   "detail_failures": sum(item["detail_failures"] for item in sources),
                   "collected_at": min(item["collected_at"] for item in sources),
                   "collected_until": max(item["collected_at"] for item in sources),
                   "regions": index["regions"], "operations": operations, "regional_coverage": matrix,
                   "snapshot_updated_at": stamp()}
        manifest = previous or {"version": 1, "profile": index["profile"], "account_hash": index["account_hash"], "kind": index["kind"], "snapshots": []}
        manifest.update(profile=REGIONAL_PROFILES[index['profile']], regional_mode=True, current=current, updated_at=current["snapshot_updated_at"])
        if not same_data:
            manifest["snapshots"].append(current)
        atomic_json(store / "manifest.json", manifest)
        atomic_json(store / "last-attempt.json", attempt)
        return {"published": True, "rows": current["rows"], "available_regions": [entry["region"] for entry in matrix if entry["snapshot_available"]], "coverage": matrix}


def prepare(workspace, plan):
    from .databases import workspace_account
    expected = workspace_account(workspace)
    if plan.get("version") != 1 or plan.get("kind") not in ("partial", "synthetic") or not re.fullmatch(r"[a-f0-9]{64}", plan.get("account_hash", "")) or expected and expected != plan["account_hash"]:
        raise DataError("Plano regional inválido ou de outra conta.")
    regions, modules = plan.get("regions"), plan.get("modules")
    if not isinstance(regions, list) or not 1 <= len(regions) <= 64 or len(regions) != len(set(regions)) or not isinstance(modules, list) or not modules or any(module not in PROFILES for module in modules):
        raise DataError("Escopo do plano regional inválido.")
    result = {}
    for module in modules:
        store = module_store(workspace, module)
        if plan["kind"] != "synthetic" and store.resolve().is_relative_to(ROOT) and not store.resolve().is_relative_to(ROOT / "data"):
            raise DataError("Inventário regional real deve ficar em data/, fora dos diretórios públicos.")
        with writer_lock(store):
            old = read_json(store / "regional-index.json")
            if old:
                check_identity(old, plan)
            all_regions = sorted(set(regions) | set(old["regions"] if old else []))
            for region in all_regions:
                region_leaf(store, region)
            index = {"version": 1, "profile": PROFILES[module], "account_hash": plan["account_hash"], "kind": plan["kind"], "regions": all_regions}
            seed_legacy(store, index)
            atomic_json(store / "regional-index.json", index)
        result[module] = publish(store)
    return {"modules": result}


def register_capture(workspace, module, folder):
    store = module_store(workspace, module)
    index = read_json(store / "regional-index.json")
    meta = read_json(folder / "capture.json")
    regions = meta.get("selected_regions", [])
    if not index or len(regions) != 1 or regions[0] not in index["regions"]:
        raise DataError("Captura deve corresponder a uma região do plano preparado.")
    if meta.get("data_kind") != index["kind"]:
        raise DataError("Tipo de captura difere do catálogo regional.")
    leaf = region_leaf(store, regions[0])
    if module == "inventory":
        from .inventory import import_inventory
        return import_inventory(folder, leaf, index["account_hash"])
    if module=='databases':
        from .databases import import_databases
        return import_databases(folder, leaf, index["account_hash"])
    from .backups import import_backups
    return import_backups(folder,leaf,index['account_hash'])


def record_attempt(workspace, module, region, *, pending=False, error=None):
    store = module_store(workspace, module)
    index = read_json(store / "regional-index.json")
    if not index or region not in index["regions"]:
        raise DataError("Tentativa fora do catálogo regional.")
    leaf = region_leaf(store, region)
    code = (error or {}).get("code", "CollectorError")
    if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,80}", code):
        code = "CollectorError"
    status = (error or {}).get("http_status")
    with writer_lock(leaf):
        atomic_json(leaf / "last-attempt.json", {"account_hash": index["account_hash"], "kind": index["kind"], "checked_at": stamp(),
                    "status": "pending" if pending else "failed", "regions": [region],
                    "operations": [] if pending else [{"operation": "Collector", "region": region, "status": "failed", "code": code,
                                                       "http_status": status if type(status) is int else None, "calls": 1, "returned": 0}]})
    return {"recorded": True}


def decorate_view(view, current=None, attempt=None, selected_region=None):
    matrix = (current or {}).get("regional_coverage") or (attempt or {}).get("regional_coverage")
    if not matrix:
        for row in view.get("records", []):
            row["observed_at"] = (current or {}).get("collected_at")
        return view
    if view.get("metadata") is not None:
        view["metadata"].update(regional_mode=True, regional_coverage=matrix,
                                snapshot_updated_at=(current or {}).get("snapshot_updated_at"), collected_until=(current or {}).get("collected_until"))
    if view.get("last_attempt") is not None:
        view["last_attempt"].update(regional_mode=True, regional_coverage=matrix)
    dates = {item["region"]: item["collected_at"] for item in matrix}
    for row in view.get("records", []):
        row["observed_at"] = dates.get(row["region"])
    selected = next((item for item in matrix if item["region"] == selected_region), None)
    if selected and not selected["snapshot_available"]:
        view.update(status="no_data" if selected["status"] in ("not_queried", "pending") else "failed", summary=None, records=[])
        view["pagination"].update(total=None, pages=0, page=1)
    elif selected and selected["status"] == "empty":
        view["status"] = "empty_index"
    return view
