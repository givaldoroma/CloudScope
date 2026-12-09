"""Bancos fictícios: CDB, PDB, autônomo, não CDB e classificação desconhecida."""

import hashlib
import json
import tempfile
from pathlib import Path

from .databases import GETS, import_databases


def demo_payload():
    rows = []
    definitions = [("cdb-a", "Database", True, None), ("cdb-b", "Database", True, None),
                   ("legado", "Database", False, None), ("pendente", "Database", None, None),
                   ("pdb-a1", "PluggableDatabase", None, "cdb-a"), ("pdb-a2", "PluggableDatabase", None, "cdb-a"),
                   ("pdb-b1", "PluggableDatabase", None, "cdb-b"), ("adb-a", "AutonomousDatabase", None, None),
                   ("adb-b", "AutonomousDatabase", None, "acdb"), ("acdb", "AutonomousContainerDatabase", True, None)]
    for name, kind, is_cdb, parent in definitions:
        failed = name == "pendente"
        home = f"demo-home-{name}" if kind == "Database" and not failed else None
        rows.append({"resource_id": "demo-" + name, "resource_type": kind, "display_name": "demo-" + name,
            "region": "sa-saopaulo-1" if name != "adb-a" else "us-ashburn-1", "compartment_id": "demo-compartment-0",
            "compartment_name": "demo-laboratorio", "state": "AVAILABLE", "time_created": "2026-01-05T00:00:00Z",
            "db_name": None if failed else "DEMO_" + name.upper().replace('-', '_'), "db_unique_name": None,
            "db_version": "19.0.0.0" if home or kind in ("AutonomousDatabase", "AutonomousContainerDatabase") else None,
            "patch_version": "19.27.0.0" if kind == "PluggableDatabase" else None, "is_cdb": is_cdb,
            "parent_id": "demo-" + parent if parent else None, "db_home_id": home,
            "db_system_id": "demo-system-0" if home else None, "vm_cluster_id": None,
            "open_mode": "READ_WRITE" if kind == "PluggableDatabase" else None,
            "detail_status": "failed" if failed else "passed", "home_status": "not_queried" if failed else "passed" if home else "not_applicable",
            "pdb_list_status": "passed" if kind == "Database" and is_cdb is not False else "not_applicable",
            "pdb_count": 2 if name == "cdb-a" else 1 if name == "cdb-b" else 0 if failed else None,
            "listed_in_parent": True if kind == "PluggableDatabase" else None,
            "source": "OCI_RESOURCE_SEARCH" if failed else "OCI_DATABASE", "discovery": "search+pdb_list" if kind == "PluggableDatabase" else "search"})
    regions = ["sa-saopaulo-1", "us-ashburn-1"]
    ops = [{"operation": "SearchResources", "region": region, "status": "passed", "returned": sum(row["region"] == region for row in rows)} for region in regions]
    children = []
    for row in rows:
        ops.append({"operation": GETS[row["resource_type"]], "region": row["region"], "resource_id": row["resource_id"], "status": row["detail_status"]})
        if row["db_home_id"]:
            ops.append({"operation": "GetDbHome", "region": row["region"], "resource_id": row["db_home_id"], "status": "passed"})
        if row["pdb_list_status"] == "passed":
            ids = [child["resource_id"] for child in rows if child["parent_id"] == row["resource_id"]]
            children.append({"parent_id": row["resource_id"], "region": row["region"], "status": "passed", "ids": ids})
            ops.append({"operation": "ListPluggableDatabases", "region": row["region"], "resource_id": row["resource_id"], "status": "passed", "returned": len(ids)})
    raw = json.dumps(rows).encode()
    meta = {"version": 1, "source_type": "OCI_DATABASE_INVENTORY", "data_kind": "synthetic", "account_hash": hashlib.sha256(b'demo-tenancy-ficticia').hexdigest(),
            "collected_at": "2026-01-12T00:00:00Z", "selected_regions": regions, "operations": ops,
            "roots": [{"resource_id": row["resource_id"], "resource_type": row["resource_type"], "region": row["region"]} for row in rows],
            "child_lists": children, "discovery_complete": True, "complete_tenancy": False, "sql_used": False,
            "rows": len(rows), "data_file": "resources.json", "sha256": hashlib.sha256(raw).hexdigest()}
    return meta, raw


def generate_database_demo(store):
    meta, raw = demo_payload()
    with tempfile.TemporaryDirectory(prefix="cloudscope-db-demo-") as directory:
        folder = Path(directory)
        (folder / "resources.json").write_bytes(raw)
        (folder / "capture.json").write_text(json.dumps(meta), encoding="utf-8")
        return import_databases(folder, store)
