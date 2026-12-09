"""Metadados de bancos pelo plano de controle OCI; nenhuma conexão SQL."""

import hashlib
import json
import uuid
from pathlib import Path

from oci_reader import safe_error, utc_now

ROOT = Path(__file__).resolve().parents[1]
TYPES = ("Database", "PluggableDatabase", "AutonomousDatabase", "AutonomousContainerDatabase")
QUERY = "query database, pluggabledatabase, autonomousdatabase, autonomouscontainerdatabase resources"
GETTERS = {"Database": "get_database", "PluggableDatabase": "get_pluggable_database",
           "AutonomousDatabase": "get_autonomous_database", "AutonomousContainerDatabase": "get_autonomous_container_database"}
OPERATIONS = {"Database": "GetDatabase", "PluggableDatabase": "GetPluggableDatabase",
              "AutonomousDatabase": "GetAutonomousDatabase", "AutonomousContainerDatabase": "GetAutonomousContainerDatabase"}
MAX_ROWS = 1000


def base_record(item, region, names, kind=None, parent=None):
    resource_type = kind or item.resource_type
    return {"resource_id": getattr(item, "identifier", None) or item.id, "resource_type": resource_type,
            "display_name": getattr(item, "display_name", None) or getattr(item, "pdb_name", None),
            "region": region, "compartment_id": item.compartment_id, "compartment_name": names.get(item.compartment_id),
            "state": item.lifecycle_state, "time_created": str(item.time_created) if getattr(item, "time_created", None) else None,
            "db_name": None, "db_unique_name": None, "db_version": None, "patch_version": None,
            "is_cdb": None, "parent_id": parent, "db_home_id": None, "db_system_id": None, "vm_cluster_id": None,
            "open_mode": None, "detail_status": "failed", "home_status": "not_queried", "pdb_list_status": "not_applicable",
            "pdb_count": None, "listed_in_parent": True if parent else None,
            "source": "OCI_PDB_LIST" if parent else "OCI_RESOURCE_SEARCH",
            "discovery": "pdb_list" if parent else "search"}


def collect_databases(reader, output, regions=None, discover=True):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise ValueError("Bancos reais devem ficar em data/, fora dos arquivos públicos.")
    if discover:
        reader.discover()
    available = {item["region"] for item in reader.regions if item["status"] == "READY"}
    selected = [reader.home_region] if not regions or regions == ["home"] else sorted(available) if regions == ["all"] else sorted(set(regions))
    if not selected or any(region not in available for region in selected):
        raise ValueError("Selecione somente regiões inscritas e READY.")
    folder = target / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    names = {item["id"]: item["name"] for item in reader.compartments}
    records, roots, child_lists, operations = [], [], [], list(reader.operations)
    complete = True
    for region in selected:
        search = reader.client(reader.oci.resource_search.ResourceSearchClient, region)
        indexed, page, seen = [], None, set()
        try:
            for _ in range(10):
                options = {"limit": 1000, **({"page": page} if page else {})}
                result = search.search_resources(reader.oci.resource_search.models.StructuredSearchDetails(query=QUERY), **options)
                indexed.extend(result.data.items)
                if len(records) + len(indexed) > MAX_ROWS:
                    raise ValueError("Limite de mil bancos/contêineres por captura excedido.")
                page = result.headers.get("opc-next-page")
                if not page:
                    break
                if page in seen:
                    raise ValueError("Paginação Search repetida.")
                seen.add(page)
            else:
                raise ValueError("Limite de paginação Search excedido.")
            if len({item.identifier for item in indexed}) != len(indexed) or any(item.resource_type not in TYPES for item in indexed):
                raise ValueError("Tipos ou identificadores inesperados na busca de bancos.")
            operations.append({"operation": "SearchResources", "region": region, "status": "passed", "returned": len(indexed)})
        except Exception as exc:
            if getattr(exc, "status", None) == 401:
                raise
            complete = False
            operations.append({"operation": "SearchResources", "region": region, **safe_error(exc)})
            continue
        client = reader.client(reader.oci.database.DatabaseClient, region)
        rows = {item.identifier: base_record(item, region, names) for item in indexed}
        root_ids = set(rows)
        roots.extend({"resource_id": item.identifier, "resource_type": item.resource_type, "region": region} for item in indexed)
        home_cache = {}

        def detail(row):
            kind, identifier = row["resource_type"], row["resource_id"]
            original = dict(row)
            try:
                value = getattr(client, GETTERS[kind])(identifier).data
                if value.id != identifier:
                    raise ValueError("A consulta de detalhe retornou outro banco.")
                row.update(display_name=getattr(value, "display_name", None) or getattr(value, "pdb_name", None) or getattr(value, "db_name", None),
                           compartment_id=value.compartment_id, compartment_name=names.get(value.compartment_id), state=value.lifecycle_state,
                           time_created=str(value.time_created) if getattr(value, "time_created", None) else None,
                           db_name=getattr(value, "db_name", None) or getattr(value, "pdb_name", None),
                           db_unique_name=getattr(value, "db_unique_name", None), patch_version=getattr(value, "patch_version", None),
                           open_mode=getattr(value, "open_mode", None), detail_status="passed", source="OCI_DATABASE")
                if kind == "Database":
                    row.update(is_cdb=value.is_cdb, db_home_id=value.db_home_id,
                               db_system_id=getattr(value, "db_system_id", None), vm_cluster_id=getattr(value, "vm_cluster_id", None))
                    home_id = value.db_home_id
                    if home_id and home_id not in home_cache:
                        try:
                            home = client.get_db_home(home_id).data
                            if home.id != home_id:
                                raise ValueError("Database Home divergente.")
                            home_cache[home_id] = ("passed" if home.db_version else "not_reported", home.db_version)
                            operations.append({"operation": "GetDbHome", "region": region, "resource_id": home_id, "status": "passed"})
                        except Exception as exc:
                            if getattr(exc, "status", None) == 401:
                                raise
                            home_cache[home_id] = ("failed", None)
                            operations.append({"operation": "GetDbHome", "region": region, "resource_id": home_id, **safe_error(exc)})
                    status, version = home_cache.get(home_id, ("not_reported", None))
                    row.update(db_version=version, home_status=status)
                elif kind == "PluggableDatabase":
                    row.update(parent_id=value.container_database_id, home_status="not_applicable")
                else:
                    row.update(db_version=getattr(value, "db_version", None), home_status="not_applicable")
                    if kind == "AutonomousDatabase":
                        row["parent_id"] = value.autonomous_container_database_id
                    else:
                        row.update(is_cdb=True, vm_cluster_id=getattr(value, "cloud_autonomous_vm_cluster_id", None) or getattr(value, "autonomous_vm_cluster_id", None))
                operations.append({"operation": OPERATIONS[kind], "region": region, "resource_id": identifier, "status": "passed"})
            except Exception as exc:
                if getattr(exc, "status", None) == 401:
                    raise
                # Mantém somente o que foi descoberto no índice ou na listagem.
                row.clear()
                row.update(original)
                operations.append({"operation": OPERATIONS[kind], "region": region, "resource_id": identifier, **safe_error(exc)})

        for row in list(rows.values()):
            if row["resource_type"] != "Database":
                continue
            detail(row)
            if row["is_cdb"] is False:
                continue
            row["pdb_list_status"] = "failed"
            children, token, seen_pages = [], None, set()
            try:
                for _ in range(10):
                    options = {"database_id": row["resource_id"], "limit": 100, **({"page": token} if token else {})}
                    result = client.list_pluggable_databases(**options)
                    children.extend(result.data)
                    if len(children) > MAX_ROWS:
                        raise ValueError("Limite de PDBs por banco excedido.")
                    token = result.headers.get("opc-next-page")
                    if not token:
                        break
                    if token in seen_pages:
                        raise ValueError("Paginação PDB repetida.")
                    seen_pages.add(token)
                else:
                    raise ValueError("Limite de paginação PDB excedido.")
                if len({child.id for child in children}) != len(children) or any(child.container_database_id != row["resource_id"] for child in children):
                    raise ValueError("Referências ou IDs de PDB inconsistentes.")
                if len(records) + len(set(rows) | {child.id for child in children}) > MAX_ROWS:
                    raise ValueError("Limite global de bancos/PDBs excedido.")
                staged_children = {}
                for child in children:
                    child_row = base_record(child, region, names, "PluggableDatabase", row["resource_id"])
                    if child.id in rows:
                        if rows[child.id]["resource_type"] != "PluggableDatabase":
                            raise ValueError("Identificador de PDB reutilizado por outro tipo.")
                        if rows[child.id]["parent_id"] not in (None, row["resource_id"]):
                            raise ValueError("PDB listado em mais de um CDB.")
                        if child.id in root_ids:
                            child_row["discovery"] = "search+pdb_list"
                    staged_children[child.id] = child_row
                rows.update(staged_children)
                row.update(pdb_list_status="passed", pdb_count=len(children))
                child_lists.append({"parent_id": row["resource_id"], "region": region, "status": "passed", "ids": [child.id for child in children]})
                operations.append({"operation": "ListPluggableDatabases", "region": region, "resource_id": row["resource_id"], "status": "passed", "returned": len(children)})
            except Exception as exc:
                if getattr(exc, "status", None) == 401:
                    raise
                complete = False
                child_lists.append({"parent_id": row["resource_id"], "region": region, "status": "failed", "ids": []})
                operations.append({"operation": "ListPluggableDatabases", "region": region, "resource_id": row["resource_id"], **safe_error(exc)})
        for row in rows.values():
            if row["resource_type"] != "Database":
                detail(row)
        lists_by_parent = {item["parent_id"]: set(item["ids"]) for item in child_lists if item["region"] == region and item["status"] == "passed"}
        for row in rows.values():
            if row["resource_type"] == "PluggableDatabase" and row["parent_id"] in lists_by_parent:
                row["listed_in_parent"] = row["resource_id"] in lists_by_parent[row["parent_id"]]
        records.extend(rows.values())
    records.sort(key=lambda row: (row["region"], row["resource_id"]))
    raw = json.dumps(records, ensure_ascii=False, sort_keys=True).encode()
    (folder / "resources.json").write_bytes(raw)
    meta = {"version": 1, "source_type": "OCI_DATABASE_INVENTORY", "data_kind": "partial",
            "account_hash": reader.account_hash, "collected_at": utc_now(), "sdk_version": reader.oci.__version__,
            "selected_regions": selected, "resource_types": list(TYPES), "query": QUERY, "roots": roots,
            "child_lists": child_lists, "discovery_complete": complete, "complete_tenancy": False,
            "sql_used": False, "operations": operations, "rows": len(records), "data_file": "resources.json",
            "sha256": hashlib.sha256(raw).hexdigest()}
    (folder / "capture.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "captured" if complete else "diagnostic_only", "capture": str(folder),
            "rows": len(records), "regions": selected, "complete_tenancy": False, "sql_used": False}
