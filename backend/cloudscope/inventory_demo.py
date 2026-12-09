"""Fixture de inventário pública: nenhuma configuração ou captura real é lida."""

import hashlib
import json
import tempfile
from pathlib import Path

from .inventory import TYPES, import_inventory


def generate_inventory_demo(store):
    records = []
    kinds = ("Instance", "Instance", "Instance", "Volume", "Volume", "Volume", "BootVolume", "BootVolume")
    for index, kind in enumerate(kinds):
        region = ("sa-saopaulo-1", "us-ashburn-1")[index % 2]
        records.append({"resource_id": f"demo-{kind.lower()}-{index}", "resource_type": kind,
            "display_name": f"demo-{'servidor' if kind == 'Instance' else 'disco'}-{index + 1:02d}",
            "region": region, "compartment_id": f"demo-compartment-{index % 2}",
            "compartment_name": ("demo-laboratorio", "demo-aplicacao")[index % 2],
            "state": "STOPPED" if index == 1 else "RUNNING" if kind == "Instance" else "AVAILABLE",
            "availability_domain": f"DEMO:AD-{index % 2 + 1}", "time_created": "2026-01-05T00:00:00Z",
            "shape": "VM.Standard.E4.Flex" if kind == "Instance" else None,
            "ocpus": "2" if kind == "Instance" else None, "memory_gbs": "16" if kind == "Instance" else None,
            "size_gbs": (50 if kind == "BootVolume" else 100 + index * 25) if kind != "Instance" else None,
            "detail_status": "passed", "source": "OCI_COMPUTE" if kind == "Instance" else "OCI_BLOCK_STORAGE"})
    raw = json.dumps(records, ensure_ascii=False).encode()
    operations = [{"operation": "SearchResources", "region": region, "status": "passed", "returned": 4}
                  for region in ("sa-saopaulo-1", "us-ashburn-1")]
    operations += [{"operation": {"Instance": "GetInstance", "Volume": "GetVolume", "BootVolume": "GetBootVolume"}[row["resource_type"]],
                    "region": row["region"], "status": "passed", "resource_id": row["resource_id"]} for row in records]
    meta = {"version": 1, "source_type": "OCI_INVENTORY", "data_kind": "synthetic",
            "account_hash": hashlib.sha256(b"demo-tenancy-ficticia").hexdigest(),
            "collected_at": "2026-01-12T00:00:00Z", "selected_regions": ["sa-saopaulo-1", "us-ashburn-1"],
            "resource_types": list(TYPES), "search_complete": True, "complete_tenancy": False,
            "operations": operations, "rows": len(records), "data_file": "resources.json", "sha256": hashlib.sha256(raw).hexdigest()}
    with tempfile.TemporaryDirectory(prefix="cloudscope-inventory-demo-") as directory:
        folder = Path(directory)
        (folder / "resources.json").write_bytes(raw)
        (folder / "capture.json").write_text(json.dumps(meta), encoding="utf-8")
        return import_inventory(folder, store)
