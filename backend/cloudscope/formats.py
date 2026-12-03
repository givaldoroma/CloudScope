"""Inspeção de cabeçalhos sem publicar dados na base analítica."""

import csv
import gzip
import io
from pathlib import Path


class DataError(ValueError):
    """Entrada não suportada ou inconsistente."""


REQUIRED = (
    "lineItem/referenceNo", "lineItem/TenantId", "lineItem/intervalUsageStart",
    "lineItem/intervalUsageEnd", "product/service", "product/compartmentId",
    "product/compartmentName", "product/region", "product/resourceId",
    "cost/myCost", "cost/currencyCode", "lineItem/isCorrection",
    "lineItem/backReferenceNo",
)
MAX_BYTES = 32 * 1024 * 1024


def read_source(path: Path) -> bytes:
    suffix = path.name.lower()
    if not (suffix.endswith(".csv") or suffix.endswith(".csv.gz")):
        raise DataError("Use um arquivo .csv ou .csv.gz.")
    opener = gzip.open if suffix.endswith(".gz") else open
    with opener(path, "rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise DataError("Limite desta versão: 32 MiB descompactados por arquivo.")
    return data


def csv_reader(data: bytes) -> csv.DictReader:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DataError("O arquivo deve usar UTF-8.") from exc
    return csv.DictReader(io.StringIO(text, newline=""), strict=True)


def inspect_bytes(data: bytes) -> dict:
    reader = csv_reader(data)
    headers = reader.fieldnames or []
    if not headers or len(headers) != len(set(headers)):
        raise DataError("Cabeçalho vazio ou com colunas duplicadas.")
    if "lineItem/referenceNo" in headers or "cost/myCost" in headers:
        detected = "oci-proprietary"
    elif {"BilledCost", "BillingCurrency", "ChargePeriodStart"}.issubset(headers):
        detected = "focus"
    else:
        detected = "unknown"
    missing = [name for name in REQUIRED if name not in headers]
    return {"detected_format": detected, "supported_profile": "oci-proprietary-v1",
            "supported": detected == "oci-proprietary" and not missing,
            "columns": headers, "missing_columns": missing}


def inspect_file(path: Path) -> dict:
    return inspect_bytes(read_source(path))
