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
CSV_PROFILES = ("oci-proprietary-v1", "oci-proprietary-v2")
ALIASES_V2 = {"lineItem/tenantId": "lineItem/TenantId",
              "lineItem/backreferenceNo": "lineItem/backReferenceNo"}


def profile_scale(profile: str) -> int:
    if profile not in CSV_PROFILES:
        raise DataError("Perfil CSV não suportado.")
    return 18 if profile == "oci-proprietary-v2" else 8


def canonical_headers(headers: list[str], profile: str) -> list[str]:
    profile_scale(profile)
    mapped = [ALIASES_V2.get(name, name) if profile == "oci-proprietary-v2" else name for name in headers]
    if len(mapped) != len(set(mapped)):
        raise DataError("Cabeçalhos duplicados ou ambíguos após mapear variantes conhecidas.")
    return mapped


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


def inspect_bytes(data: bytes, profile: str = "oci-proprietary-v1") -> dict:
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
    canonical = canonical_headers(headers, profile)
    missing = [name for name in REQUIRED if name not in canonical]
    return {"detected_format": detected, "supported_profile": profile,
            "supported": detected == "oci-proprietary" and not missing,
            "columns": headers, "missing_columns": missing,
            "mapped_columns": {old: new for old, new in zip(headers, canonical) if old != new},
            "precision_scale": profile_scale(profile)}


def inspect_file(path: Path, profile: str = "oci-proprietary-v1") -> dict:
    return inspect_bytes(read_source(path), profile)
