"""Teste de ListObjects/GetObject sem importar custos nem alterar a OCI."""

import csv
import hashlib
import io
import json
import uuid
import zlib
from pathlib import Path

from oci_reader import safe_error, utc_now

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_BYTES = 64 * 1024
HEADER_BYTES = 1024 * 1024


def inspect_header(sample):
    """Inspeciona somente o cabeçalho; uma amostra não valida o arquivo inteiro."""
    try:
        raw = (zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(sample, HEADER_BYTES + 1)
               if sample.startswith(b"\x1f\x8b") else sample[:HEADER_BYTES + 1])
        if b"\n" not in raw[:HEADER_BYTES]:
            return {"status": "incomplete", "detail": "Cabeçalho não coube na amostra limitada."}
        first = raw.split(b"\n", 1)[0].decode("utf-8-sig")
        columns = next(csv.reader(io.StringIO(first), strict=True))
        if not columns or len(columns) != len(set(columns)):
            raise ValueError("Cabeçalho vazio ou duplicado.")
        if {"lineItem/referenceNo", "cost/myCost"}.issubset(columns):
            detected = "oci-proprietary"
        elif {"BilledCost", "BillingCurrency", "ChargePeriodStart"}.issubset(columns):
            detected = "focus"
        else:
            detected = "unknown"
        return {"status": "inspected", "detected_format": detected, "column_count": len(columns),
                "detail": "Somente cabeçalho; linhas, correções e totais não foram validados."}
    except (ValueError, UnicodeError, csv.Error, zlib.error, StopIteration):
        return {"status": "unrecognized", "detail": "A amostra não contém um cabeçalho CSV reconhecido."}


def test_cost_reports(reader, output):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not any(target.is_relative_to(ROOT / part) for part in ("data", ".runtime")):
        raise ValueError("Diagnóstico real deve ficar em data/ ou .runtime/, fora dos arquivos públicos.")
    if not reader.home_region:
        raise ValueError("Execute a descoberta de regiões primeiro.")
    folder = target / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    report = {"checked_at": utc_now(), "account_hash": reader.account_hash,
              "home_region": reader.home_region, "scope": "tenancy", "status": "failed",
              "operations": [], "sample_only": True, "imported": False}
    storage = reader.client(reader.oci.object_storage.ObjectStorageClient, reader.home_region)
    try:
        try:
            response = storage.list_objects("bling", reader.tenancy, prefix="reports/cost-csv", limit=1,
                                            fields="name,size,md5,timeCreated,timeModified")
            objects = response.data.objects
            report["operations"].append({"operation": "ListObjects", "status": "passed", "listed": len(objects)})
        except Exception as exc:
            report["operations"].append({"operation": "ListObjects", **safe_error(exc)})
            return report
        if not objects:
            report["status"] = "empty"
            report["detail"] = "Listagem autorizada, sem objetos neste prefixo; download não testado."
            return report
        selected = objects[0]
        # Nome e tamanho reais ficam apenas no diagnóstico privado, nunca no console.
        report["object"] = {"name": selected.name, "size": selected.size}
        try:
            response = storage.get_object("bling", reader.tenancy, selected.name,
                                          range=f"bytes=0-{SAMPLE_BYTES - 1}")
            sample = bytearray()
            try:
                for chunk in response.data.iter_content(chunk_size=SAMPLE_BYTES):
                    sample.extend(chunk[:SAMPLE_BYTES - len(sample)])
                    if len(sample) == SAMPLE_BYTES:
                        break
            finally:
                response.data.close()
            if not sample:
                raise ValueError("Amostra vazia.")
            (folder / "sample.csv.gz.part").write_bytes(sample)
            report["operations"].append({"operation": "GetObject", "status": "passed", "sample_bytes": len(sample)})
            report["sample_sha256"] = hashlib.sha256(sample).hexdigest()
            report["header"] = inspect_header(sample)
            report["status"] = "passed"
        except Exception as exc:
            report["operations"].append({"operation": "GetObject", **safe_error(exc)})
        return report
    finally:
        report["report"] = str(folder / "check.local.json")
        (folder / "check.local.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def console_result(report):
    """Não expõe nome de objeto, identificadores da conta ou linhas de consumo."""
    return {key: report[key] for key in ("status", "home_region", "operations", "sample_only", "imported",
                                         "header", "detail", "report") if key in report}
