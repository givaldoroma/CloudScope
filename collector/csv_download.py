"""Captura limitada de relatórios completos, com metadados privados e sem ingestão."""

import base64
import hashlib
import json
import uuid
from pathlib import Path

from oci_reader import utc_now

ROOT = Path(__file__).resolve().parents[1]
MAX_COMPRESSED = 8 * 1024 * 1024


def download_reports(reader, output, max_files=2):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise ValueError("Capturas reais devem ficar em data/, fora dos arquivos públicos.")
    if not 1 <= max_files <= 4 or not reader.home_region:
        raise ValueError("Informe home region e entre um e quatro arquivos.")
    storage = reader.client(reader.oci.object_storage.ObjectStorageClient, reader.home_region)
    objects, seen, start = [], set(), None
    for _ in range(20):
        options = {"prefix": "reports/cost-csv", "limit": 1000,
                   "fields": "name,size,md5,timeCreated,timeModified"}
        if start:
            options["start"] = start
        response = storage.list_objects("bling", reader.tenancy, **options)
        objects.extend(response.data.objects)
        start = response.data.next_start_with
        if not start:
            break
        if start in seen:
            raise ValueError("Paginação de relatórios repetida.")
        seen.add(start)
    else:
        raise ValueError("Listagem excedeu vinte páginas; captura recusada.")
    if not objects:
        raise ValueError("Nenhum relatório listado; ausência não representa custo zero.")
    if len({item.name for item in objects}) != len(objects):
        raise ValueError("Listagem com nomes repetidos; captura recusada.")
    selected = sorted(objects, key=lambda item: (str(item.time_created), item.name), reverse=True)[:max_files]
    if any(item.size is None or not 0 < item.size <= MAX_COMPRESSED for item in selected):
        raise ValueError("Relatório excede o limite de 8 MiB comprimidos ou não informa tamanho válido.")
    folder = target / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    files = []
    for index, item in enumerate(selected):
        response = storage.get_object("bling", reader.tenancy, item.name)
        raw = bytearray()
        try:
            for chunk in response.data.iter_content(chunk_size=65536):
                if len(raw) + len(chunk) > MAX_COMPRESSED:
                    raise ValueError("Download excedeu 8 MiB; captura não será publicada.")
                raw.extend(chunk)
        finally:
            response.data.close()
        if len(raw) != item.size:
            raise ValueError("Tamanho baixado difere da listagem; captura recusada.")
        md5 = base64.b64encode(hashlib.md5(raw, usedforsecurity=False).digest()).decode()
        if not item.md5 or md5 != item.md5:
            raise ValueError("MD5 ausente ou divergente; captura recusada.")
        name = f"report-{index:02d}.csv.gz"
        (folder / name).write_bytes(raw)
        files.append({"file": name, "object_name": item.name, "bytes": len(raw), "md5": md5,
                      "sha256": hashlib.sha256(raw).hexdigest(), "object_created_at": str(item.time_created)})
    capture = {"version": 1, "source_type": "OCI_COST_REPORT_CAPTURE", "scope": "tenancy",
               "account_hash": reader.account_hash, "collected_at": utc_now(),
               "home_region": reader.home_region, "sdk_version": reader.oci.__version__,
               "selection": "newest_by_object_creation", "listed_objects": len(objects),
               "complete_tenancy": False, "files": files}
    path = folder / "capture.local.json"
    path.write_text(json.dumps(capture, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"status": "captured", "capture": str(path), "files": len(files),
            "listed_objects": len(objects), "complete_tenancy": False}
