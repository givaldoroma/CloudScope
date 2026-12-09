"""Inventário observado: índice Search para descoberta e APIs de serviço para detalhes."""

import hashlib
import json
import uuid
from decimal import Decimal
from pathlib import Path

from oci_reader import safe_error, utc_now

ROOT = Path(__file__).resolve().parents[1]
TYPES = ("Instance", "Volume", "BootVolume")
QUERY = "query instance, volume, bootvolume resources"
MAX_RESOURCES = 1000


def decimal_text(value):
    if value is None:
        return None
    parsed = Decimal(str(value))
    if not parsed.is_finite() or parsed < 0:
        raise ValueError("Capacidade inválida no recurso.")
    return format(parsed, "f")


def collect_inventory(reader, output, regions=None, discover=True):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise ValueError("Inventário real deve ficar em data/, fora dos arquivos públicos.")
    if discover:
        reader.discover()
    available = {item["region"] for item in reader.regions if item["status"] == "READY"}
    selected = [reader.home_region] if not regions or regions == ["home"] else sorted(available) if regions == ["all"] else sorted(set(regions))
    if not selected or any(region not in available for region in selected):
        raise ValueError("Selecione somente regiões inscritas e READY nesta conta.")
    folder = target / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    names = {item["id"]: item["name"] for item in reader.compartments}
    records, operations = [], list(reader.operations)
    search_complete = True
    for region in selected:
        search = reader.client(reader.oci.resource_search.ResourceSearchClient, region)
        indexed, page, seen = [], None, set()
        try:
            for _ in range(10):
                options = {"limit": 1000}
                if page:
                    options["page"] = page
                details = reader.oci.resource_search.models.StructuredSearchDetails(query=QUERY)
                response = search.search_resources(details, **options)
                indexed.extend(response.data.items)
                if len(records) + len(indexed) > MAX_RESOURCES:
                    raise ValueError("Limite de mil recursos por captura excedido.")
                page = response.headers.get("opc-next-page")
                if not page:
                    break
                if page in seen:
                    raise ValueError("Paginação Search repetida.")
                seen.add(page)
            else:
                raise ValueError("Limite de paginação Search excedido.")
            if len({item.identifier for item in indexed}) != len(indexed):
                raise ValueError("Identificadores repetidos na descoberta Search.")
            operations.append({"operation": "SearchResources", "region": region, "status": "passed", "returned": len(indexed)})
        except Exception as exc:
            if getattr(exc, "status", None) == 401:
                raise
            operations.append({"operation": "SearchResources", "region": region, **safe_error(exc)})
            search_complete = False
            continue
        compute = reader.client(reader.oci.core.ComputeClient, region)
        storage = reader.client(reader.oci.core.BlockstorageClient, region)
        for item in indexed:
            if item.resource_type not in TYPES:
                raise ValueError("Tipo não autorizado retornado pela descoberta Search.")
            record = {"resource_id": item.identifier, "resource_type": item.resource_type,
                      "display_name": item.display_name, "region": region,
                      "compartment_id": item.compartment_id, "compartment_name": names.get(item.compartment_id),
                      "state": item.lifecycle_state, "availability_domain": item.availability_domain,
                      "time_created": str(item.time_created) if item.time_created else None,
                      "shape": None, "ocpus": None, "memory_gbs": None, "size_gbs": None,
                      "detail_status": "failed", "source": "OCI_RESOURCE_SEARCH"}
            operation = {"Instance": "GetInstance", "Volume": "GetVolume", "BootVolume": "GetBootVolume"}[item.resource_type]
            try:
                if item.resource_type == "Instance":
                    detail = compute.get_instance(item.identifier).data
                    shape = getattr(detail, "shape_config", None)
                    record.update(shape=detail.shape, ocpus=decimal_text(getattr(shape, "ocpus", None)),
                                  memory_gbs=decimal_text(getattr(shape, "memory_in_gbs", None)))
                else:
                    method = storage.get_volume if item.resource_type == "Volume" else storage.get_boot_volume
                    detail = method(item.identifier).data
                    record["size_gbs"] = detail.size_in_gbs
                if detail.id != item.identifier:
                    raise ValueError("API de detalhe retornou outro identificador.")
                record.update(display_name=detail.display_name, state=detail.lifecycle_state,
                              compartment_id=detail.compartment_id, compartment_name=names.get(detail.compartment_id),
                              availability_domain=getattr(detail, "availability_domain", None),
                              time_created=str(detail.time_created) if detail.time_created else None,
                              detail_status="passed", source="OCI_COMPUTE" if item.resource_type == "Instance" else "OCI_BLOCK_STORAGE")
                operations.append({"operation": operation, "region": region, "status": "passed", "resource_id": item.identifier})
            except Exception as exc:
                if getattr(exc, "status", None) == 401:
                    raise
                record.update(shape=None, ocpus=None, memory_gbs=None, size_gbs=None)
                operations.append({"operation": operation, "region": region, "resource_id": item.identifier, **safe_error(exc)})
            # Não serializa tags, metadata, user_data ou o objeto completo do SDK.
            records.append(record)
    records.sort(key=lambda row: (row["region"], row["resource_type"], row["resource_id"]))
    raw = json.dumps(records, ensure_ascii=False, sort_keys=True).encode()
    (folder / "resources.json").write_bytes(raw)
    meta = {"version": 1, "source_type": "OCI_INVENTORY", "data_kind": "partial",
            "account_hash": reader.account_hash, "collected_at": utc_now(), "sdk_version": reader.oci.__version__,
            "home_region": reader.home_region, "selected_regions": selected, "resource_types": list(TYPES),
            "discovery": "OCI_RESOURCE_SEARCH", "query": QUERY, "search_complete": search_complete,
            "complete_tenancy": False, "operations": operations, "rows": len(records),
            "data_file": "resources.json", "sha256": hashlib.sha256(raw).hexdigest()}
    (folder / "capture.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "captured" if search_complete else "diagnostic_only", "capture": str(folder),
            "rows": len(records), "regions": selected, "complete_tenancy": False}
