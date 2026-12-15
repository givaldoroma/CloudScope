"""Snapshots de bancos e vínculos CDB/PDB obtidos das APIs OCI, sem SQL remoto."""

import hashlib
import json
import os
import re
import uuid
from pathlib import Path

import duckdb

from .formats import DataError
from .ingest import parse_time, stamp, writer_lock
from .inventory import account_for_cost_store, operations_summary
from .regional import REGIONAL_PROFILES, decorate_view

ROOT = Path(__file__).resolve().parents[2]
PROFILE = "oci-databases-v1"
TYPES = ("Database", "PluggableDatabase", "AutonomousDatabase", "AutonomousContainerDatabase")
GETS = dict(zip(TYPES, ("GetDatabase", "GetPluggableDatabase", "GetAutonomousDatabase", "GetAutonomousContainerDatabase")))
OPS = {"ListRegionSubscriptions", "ListCompartments", "SearchResources", "GetDbHome", "ListPluggableDatabases", *GETS.values()}
COLUMNS = ("resource_id", "resource_type", "display_name", "region", "compartment_id", "compartment_name", "state", "time_created",
           "db_name", "db_unique_name", "db_version", "patch_version", "is_cdb", "parent_id", "db_home_id", "db_system_id", "vm_cluster_id",
           "open_mode", "detail_status", "home_status", "pdb_list_status", "pdb_count", "listed_in_parent", "source", "discovery")
SCHEMA = ", ".join(f"{key} {'BOOLEAN' if key in ('is_cdb', 'listed_in_parent') else 'BIGINT' if key == 'pdb_count' else 'VARCHAR'}" for key in COLUMNS)
CLASSIFICATION = """CASE WHEN resource_type='PluggableDatabase' THEN 'PDB'
    WHEN resource_type='AutonomousDatabase' THEN 'AUTONOMOUS' WHEN is_cdb=true THEN 'CDB'
    WHEN resource_type='Database' AND is_cdb=false THEN 'NON_CDB' ELSE 'UNKNOWN' END"""


def workspace_account(cost_store):
    accounts = {account_for_cost_store(cost_store)}
    for name in ("inventory", "databases", "backups", "finance"):
        for file in ("manifest.json", "last-attempt.json"):
            path = cost_store.parent / name / file
            if path.exists():
                accounts.add(json.loads(path.read_text(encoding="utf-8"))["account_hash"])
    accounts.discard(None)
    if len(accounts) > 1:
        raise DataError("As bases locais pertencem a contas diferentes.")
    return next(iter(accounts), None)


def validate_capture(folder, expected_account=None):
    paths = [folder / "capture.json", folder / "resources.json"]
    if paths[0].stat().st_size > 2 * 1024 * 1024 or paths[1].stat().st_size > 8 * 1024 * 1024:
        raise DataError("Captura de bancos excede os limites.")
    meta_raw, raw = [path.read_bytes() for path in paths]
    meta, rows = json.loads(meta_raw), json.loads(raw)
    if meta.get("version") != 1 or meta.get("source_type") != "OCI_DATABASE_INVENTORY" or meta.get("data_kind") not in ("partial", "synthetic") or meta.get("sql_used") is not False:
        raise DataError("Captura de bancos não corresponde ao contrato de metadados sem SQL.")
    account = meta.get("account_hash", "")
    if not isinstance(account, str) or not re.fullmatch(r"[a-f0-9]{64}", account) or expected_account and account != expected_account:
        raise DataError("Captura de outra conta ou conta não identificada.")
    regions = meta.get("selected_regions")
    if not isinstance(regions, list) or not regions or any(not isinstance(r, str) or not re.fullmatch(r"[a-z0-9-]{1,64}", r) for r in regions) or len(regions) != len(set(regions)):
        raise DataError("Escopo regional inválido.")
    parse_time(meta["collected_at"])
    if type(meta.get("discovery_complete")) is not bool or meta.get("data_file") != "resources.json" or hashlib.sha256(raw).hexdigest() != meta.get("sha256"):
        raise DataError("Hash ou diagnóstico de descoberta inválido.")
    if not isinstance(rows, list) or len(rows) > 1000 or len(rows) != meta.get("rows"):
        raise DataError("Contagem de bancos inválida.")
    ops = operations_summary(meta.get("operations"), OPS, 4000)
    proof = {(op["operation"], op["region"], op.get("resource_id"), op["status"]) for op in meta["operations"]}
    indexed = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(COLUMNS):
            raise DataError("Campos inesperados: carteiras, credenciais e conexões não fazem parte do inventário.")
        for key, value in row.items():
            if key in ("is_cdb", "listed_in_parent"):
                valid = value is None or type(value) is bool
            elif key == "pdb_count":
                valid = value is None or type(value) is int and 0 <= value <= 1000
            else:
                valid = value is None or isinstance(value, str) and len(value) <= 2048
            if not valid:
                raise DataError("Metadado de banco inválido.")
        if row["resource_type"] not in TYPES or row["region"] not in regions or not row["resource_id"] or not row["compartment_id"]:
            raise DataError("Banco fora do escopo ou sem identificação.")
        key = row["region"], row["resource_id"]
        if key in indexed:
            raise DataError("Banco/PDB repetido na captura.")
        indexed[key] = row
        if row["time_created"]:
            parse_time(row["time_created"])
        if row["detail_status"] not in ("passed", "failed") or row["discovery"] not in ("search", "pdb_list", "search+pdb_list"):
            raise DataError("Origem ou confirmação de banco inválida.")
        expected_source = "OCI_DATABASE" if row["detail_status"] == "passed" else "OCI_PDB_LIST" if "pdb_list" in row["discovery"] else "OCI_RESOURCE_SEARCH"
        if row["source"] != expected_source or (GETS[row["resource_type"]], row["region"], row["resource_id"], row["detail_status"]) not in proof:
            raise DataError("Consulta de detalhe do banco não comprovada.")
        if row["detail_status"] == "failed" and any(row[field] is not None for field in ("is_cdb", "db_version", "patch_version", "open_mode", "db_home_id", "db_system_id", "vm_cluster_id", "db_unique_name", "db_name")):
            raise DataError("Detalhe não confirmado deve permanecer ausente.")
        if row["home_status"] not in ("passed", "failed", "not_reported", "not_queried", "not_applicable") or row["pdb_list_status"] not in ("passed", "failed", "not_applicable"):
            raise DataError("Diagnóstico de Database Home/PDB inválido.")
        if row["home_status"] == "passed" and (not row["db_home_id"] or not row["db_version"] or ("GetDbHome", row["region"], row["db_home_id"], "passed") not in proof):
            raise DataError("Versão do Database Home não comprovada.")
        if row["pdb_list_status"] != "passed" and row["pdb_count"] is not None:
            raise DataError("Quantidade de PDBs não confirmada não pode virar zero.")
        if row["resource_type"] == "Database":
            if row["parent_id"] is not None:
                raise DataError("Banco base não recebe contêiner presumido.")
            if row["db_version"] is not None and row["home_status"] != "passed":
                raise DataError("Versão do banco base exige Database Home confirmado.")
        elif row["resource_type"] == "PluggableDatabase":
            if row["is_cdb"] is not None or row["detail_status"] == "passed" and not row["parent_id"]:
                raise DataError("Vínculo CDB/PDB ausente ou classificação inválida.")
        elif row["resource_type"] == "AutonomousContainerDatabase":
            if row["detail_status"] == "passed" and row["is_cdb"] is not True or row["parent_id"] is not None:
                raise DataError("Contêiner autônomo inválido.")
        elif row["is_cdb"] is not None:
            raise DataError("Banco autônomo não é classificado como CDB por suposição.")
    roots = meta.get("roots", [])
    children = meta.get("child_lists", [])
    if not isinstance(roots, list) or len(roots) > 1000 or not isinstance(children, list) or len(children) > 1000:
        raise DataError("Descritores de descoberta inválidos.")
    root_keys = {(item["region"], item["resource_id"]) for item in roots}
    if len(root_keys) != len(roots):
        raise DataError("Raízes da busca repetidas.")
    expected_keys = set(root_keys)
    listed_keys = set()
    for group in children:
        parent_key = group["region"], group["parent_id"]
        parent = indexed.get(parent_key)
        if not parent or parent["resource_type"] != "Database" or parent["is_cdb"] is False or group["status"] not in ("passed", "failed"):
            raise DataError("Listagem PDB sem banco de origem válido.")
        if ("ListPluggableDatabases", *parent_key, group["status"]) not in proof:
            raise DataError("Operação de listagem PDB não comprovada.")
        ids = group["ids"]
        if len(ids) != len(set(ids)) or parent["pdb_list_status"] != group["status"]:
            raise DataError("Listagem PDB duplicada ou divergente.")
        if group["status"] == "passed":
            if parent["pdb_count"] != len(ids):
                raise DataError("Contagem da listagem PDB divergente.")
            count = sum(op.get("returned", 0) for op in meta["operations"] if op["operation"] == "ListPluggableDatabases" and op["region"] == group["region"] and op.get("resource_id") == group["parent_id"] and op["status"] == "passed")
            if count != len(ids):
                raise DataError("Contagem da operação PDB não corresponde à lista preservada.")
            for identifier in ids:
                key = group["region"], identifier
                child = indexed.get(key)
                if not child or child["resource_type"] != "PluggableDatabase" or child["parent_id"] != parent["resource_id"]:
                    raise DataError("Filho PDB não corresponde ao CDB declarado.")
                expected_keys.add(key)
                listed_keys.add(key)
        elif ids:
            raise DataError("Paginação PDB incompleta não pode publicar filhos parciais.")
    if expected_keys != set(indexed):
        raise DataError("Recursos preservados não correspondem à descoberta comprovada.")
    for item in roots:
        row = indexed[item["region"], item["resource_id"]]
        if item["resource_type"] != row["resource_type"]:
            raise DataError("Tipo diverge da busca de origem.")
    for key, row in indexed.items():
        if ("search" in row["discovery"]) != (key in root_keys) or ("pdb_list" in row["discovery"]) != (key in listed_keys):
            raise DataError("Proveniência da descoberta divergente.")
        if row["parent_id"]:
            parent = indexed.get((row["region"], row["parent_id"]))
            expected_type = "Database" if row["resource_type"] == "PluggableDatabase" else "AutonomousContainerDatabase"
            if parent and (parent["resource_type"] != expected_type or parent["is_cdb"] is False):
                raise DataError("Relacionamento entre banco e contêiner inválido.")
    search = [op for op in ops if op["operation"] == "SearchResources"]
    for op in search:
        if op["status"] == "passed" and op["returned"] != sum(key[0] == op["region"] for key in root_keys):
            raise DataError("Contagem Search divergente das raízes preservadas.")
    required_parents = {key for key, row in indexed.items() if row["resource_type"] == "Database" and row["is_cdb"] is not False}
    parent_keys = {(group["region"], group["parent_id"]) for group in children}
    if required_parents != parent_keys or len(parent_keys) != len(children):
        raise DataError("Consulta PDB ausente para banco sem classificação não CDB confirmada.")
    if meta["discovery_complete"] and ({op["region"] for op in search if op["status"] == "passed"} != set(regions) or any(op["status"] == "failed" for op in search) or any(group["status"] != "passed" for group in children)):
        raise DataError("Descoberta incompleta não pode substituir snapshot válido.")
    return meta, rows, ops, hashlib.sha256(meta_raw + raw).hexdigest()


def import_databases(folder, store, expected_account=None):
    meta, rows, ops, digest = validate_capture(folder, expected_account)
    if meta["data_kind"] != "synthetic":
        for path in (folder.resolve(), store.resolve()):
            if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / "data"):
                raise DataError("Bancos reais devem ficar em data/, fora dos arquivos públicos.")
    with writer_lock(store):
        manifest_path, attempt_path = store / "manifest.json", store / "last-attempt.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
        if manifest and manifest.get("regional_mode"):
            raise DataError("Base regional consolidada: use OCI-RegionalSync.ps1 para atualizar sem perder regiões.")
        previous_attempt = json.loads(attempt_path.read_text(encoding="utf-8")) if attempt_path.exists() else None
        for previous in (manifest, previous_attempt):
            if previous and (previous.get("account_hash") != meta["account_hash"] or previous.get("kind") != meta["data_kind"]):
                raise DataError("Base de bancos vinculada a outra conta ou tipo.")
        if manifest and (manifest.get("profile") != PROFILE or parse_time(meta["collected_at"]) < parse_time(manifest["current"]["collected_at"])):
            raise DataError("Perfil incompatível ou captura anterior ao snapshot ativo.")
        attempt = {"account_hash": meta["account_hash"], "kind": meta["data_kind"], "checked_at": meta["collected_at"],
                   "regions": meta["selected_regions"], "operations": ops, "status": "pending" if meta["discovery_complete"] else "failed"}
        def save_attempt():
            pending = store / f".attempt-{uuid.uuid4().hex}.tmp"
            pending.write_text(json.dumps(attempt, ensure_ascii=False), encoding="utf-8")
            os.replace(pending, attempt_path)
        save_attempt()
        if not meta["discovery_complete"]:
            return {"status": "retained_previous" if manifest else "diagnostic_only", "published": False, "rows": None}
        if manifest and any(item["capture_hash"] == digest for item in manifest["snapshots"]):
            attempt["status"] = "passed"; save_attempt()
            return {"status": "already_imported", "published": True, "rows": manifest["current"]["rows"]}
        identifier = uuid.uuid4().hex
        pending = store / f".pending-{identifier}.parquet"
        try:
            with duckdb.connect(":memory:") as connection:
                connection.execute(f"CREATE TABLE banks ({SCHEMA})")
                if rows:
                    connection.execute("BEGIN")
                    connection.executemany("INSERT INTO banks VALUES (" + ",".join("?" for _ in COLUMNS) + ")", [[row[key] for key in COLUMNS] for row in rows])
                    connection.execute("COMMIT")
                connection.sql("SELECT * FROM banks ORDER BY region, resource_id").write_parquet(str(pending), compression="zstd")
                actual = connection.read_parquet(str(pending)).order("region, resource_id").fetchall()
                if actual != [tuple(row[key] for key in COLUMNS) for row in sorted(rows, key=lambda row: (row["region"], row["resource_id"]))]:
                    raise DataError("Reconciliação integral dos bancos com Parquet falhou.")
            relative = f"parquet/{identifier}.parquet"
            (store / "parquet").mkdir(exist_ok=True)
            os.replace(pending, store / relative)
            current = {"capture_hash": digest, "parquet": relative, "rows": len(rows), "collected_at": meta["collected_at"],
                       "regions": meta["selected_regions"], "operations": ops, "detail_failures": sum(row["detail_status"] == "failed" for row in rows)}
            manifest = manifest or {"version": 1, "profile": PROFILE, "account_hash": meta["account_hash"], "kind": meta["data_kind"], "snapshots": []}
            manifest["snapshots"].append(current); manifest["current"] = current; manifest["updated_at"] = stamp()
            path = store / f".manifest-{identifier}.tmp"
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(path, manifest_path)
            attempt["status"] = "passed"; save_attempt()
        finally:
            pending.unlink(missing_ok=True)
    return {"status": "imported", "published": True, "rows": len(rows), "detail_failures": current["detail_failures"], "regions": current["regions"], "sql_used": False}


def database_dashboard(store, *, expected_account=None, classification=None, region=None, compartment=None,
                       container=None, state=None, detail_status=None, q="", page=1, page_size=20):
    if page < 1 or not 1 <= page_size <= 100:
        raise DataError("Paginação de bancos inválida.")
    manifest_path, attempt_path = store / "manifest.json", store / "last-attempt.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    attempt = json.loads(attempt_path.read_text(encoding="utf-8")) if attempt_path.exists() else None
    for data in (manifest, attempt):
        if data and expected_account and data.get("account_hash") != expected_account:
            raise DataError("Bancos e demais bases pertencem a contas diferentes.")
    public_attempt = {key: attempt[key] for key in ("status", "checked_at", "regions", "operations")} if attempt else None
    if not manifest:
        return decorate_view({"status": "failed" if attempt and attempt["status"] != "passed" else "no_data", "metadata": None,
                "last_attempt": public_attempt, "options": None, "summary": None, "records": [],
                "pagination": {"page": 1, "page_size": page_size, "total": None, "pages": 0}}, attempt=attempt, selected_region=region)
    if manifest.get("profile") not in (PROFILE,REGIONAL_PROFILES[PROFILE]) or manifest.get("version") != 1:
        raise DataError("Manifesto de bancos incompatível.")
    current = manifest["current"]
    path = (store / current["parquet"]).resolve()
    if not path.is_relative_to(store.resolve()) or not path.is_file():
        raise DataError("Parquet de bancos ausente ou fora da base.")
    with duckdb.connect(":memory:") as connection:
        connection.read_parquet(str(path)).create_view("banks")
        connection.execute(f"CREATE VIEW classified AS SELECT *, {CLASSIFICATION} AS classification FROM banks")
        options = {"regions": current["regions"], "classifications": ["CDB", "PDB", "AUTONOMOUS", "NON_CDB", "UNKNOWN"],
                   "states": [row[0] for row in connection.sql("SELECT DISTINCT state FROM banks WHERE state IS NOT NULL ORDER BY 1").fetchall()],
                   "compartments": [{"id": row[0], "name": row[1]} for row in connection.sql("SELECT DISTINCT compartment_id, compartment_name FROM banks ORDER BY 2,1").fetchall()],
                   "containers": [{"id": row[0], "name": row[1]} for row in connection.sql("SELECT resource_id, coalesce(db_unique_name,display_name) FROM banks WHERE is_cdb=true UNION SELECT b.parent_id,coalesce(p.db_unique_name,p.display_name) FROM banks b LEFT JOIN banks p ON b.parent_id=p.resource_id AND b.region=p.region WHERE b.parent_id IS NOT NULL ORDER BY 2,1").fetchall()]}
        clauses, args = [], []
        for field, value in (("classification", classification), ("region", region), ("compartment_id", compartment), ("state", state), ("detail_status", detail_status)):
            if value:
                clauses.append(f"b.{field} = ?"); args.append(value)
        if container:
            clauses.append("(b.resource_id=? OR b.parent_id=?)"); args.extend([container, container])
        if q.strip():
            clauses.append("contains(lower(concat_ws(' ', b.resource_id,b.display_name,b.db_name,b.db_unique_name,b.compartment_name,b.db_version,b.patch_version)),lower(?))"); args.append(q.strip())
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        counts = connection.execute("SELECT count(*), count(*) FILTER(WHERE detail_status='passed'), count(*) FILTER(WHERE resource_type IN ('Database','AutonomousDatabase','AutonomousContainerDatabase')), count(*) FILTER(WHERE is_cdb=true), count(*) FILTER(WHERE resource_type='PluggableDatabase'), count(*) FILTER(WHERE resource_type='Database' AND is_cdb IS NULL), count(*) FILTER(WHERE resource_type='PluggableDatabase' AND detail_status='passed') FROM classified b" + where, args).fetchone()
        pages = (counts[0] + page_size - 1) // page_size; selected_page = min(page, max(1, pages))
        cursor = connection.execute("SELECT b.*,coalesce(p.db_unique_name,p.display_name) AS parent_name,p.detail_status AS parent_detail_status FROM classified b LEFT JOIN banks p ON b.parent_id=p.resource_id AND b.region=p.region" + where + " ORDER BY b.display_name NULLS LAST,b.region,b.resource_id LIMIT ? OFFSET ?", [*args, page_size, (selected_page-1)*page_size])
        columns = [item[0] for item in cursor.description]
        records = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return decorate_view({"status": "available" if counts[0] else "no_matches" if any((classification, region, compartment, container, state, detail_status, q.strip())) else "empty_index",
            "metadata": {"kind": manifest["kind"], "profile": manifest['profile'], "collected_at": current["collected_at"], "regions": current["regions"],
                         "version": hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest(), "complete_tenancy": False,
                         "sql_used": False, "source": "OCI Search + Database APIs", "operations": current["operations"], "detail_failures": current["detail_failures"]},
            "last_attempt": public_attempt, "options": options, "summary": dict(zip(("observed", "verified", "databases", "cdbs", "pdbs", "classification_unknown", "pdbs_verified"), counts)),
            "records": records, "pagination": {"page": selected_page, "page_size": page_size, "total": counts[0], "pages": pages}}, current, attempt, region)
