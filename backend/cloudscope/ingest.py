"""CSV OCI restrito → validação → Parquet imutável → manifesto atômico."""

import csv
import hashlib
import json
import os
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

import duckdb

from .formats import (CSV_PROFILES, DataError, REQUIRED, canonical_headers, csv_reader,
                      inspect_bytes, profile_scale, read_source)

KINDS = ("synthetic", "observed", "partial")
PROFILE = "oci-proprietary-v1"
SCHEMA = """
    reference_no VARCHAR, tenant_id VARCHAR, usage_start TIMESTAMPTZ,
    usage_end TIMESTAMPTZ, service VARCHAR, compartment_id VARCHAR,
    compartment_name VARCHAR, region VARCHAR, resource_id VARCHAR,
    currency VARCHAR, amount DECIMAL(28,8), data_kind VARCHAR,
    source_id VARCHAR, import_hash VARCHAR, row_hash VARCHAR,
    imported_at TIMESTAMPTZ, source_file_modified_at TIMESTAMPTZ
"""
COLUMNS = ["reference_no", "tenant_id", "usage_start", "usage_end", "service",
           "compartment_id", "compartment_name", "region", "resource_id", "currency",
           "amount", "data_kind", "source_id", "import_hash", "row_hash",
           "imported_at", "source_file_modified_at"]


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_time(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat()
    except ValueError as exc:
        raise DataError("Data inválida: use ISO 8601 com fuso horário.") from exc


def parse_amount(value: str, scale: int = 8) -> Decimal:
    if scale not in (8, 18):
        raise DataError("Escala monetária não suportada.")
    if not re.fullmatch(rf"-?\d+(?:\.\d{{1,{scale}}})?", value):
        raise DataError(f"Custo inválido: use ponto decimal e no máximo {scale} casas; vazio não é zero.")
    try:
        amount = Decimal(value)
        if amount.copy_abs() >= Decimal("1e20"):
            raise DataError(f"Custo excede DECIMAL({20 + scale},{scale}).")
        return amount
    except InvalidOperation as exc:
        raise DataError("Custo inválido.") from exc


def totals(rows: list[dict], scale: int = 8) -> dict[str, str]:
    result = {}
    with localcontext() as ctx:
        ctx.prec = 50
        for row in rows:
            currency = row["currency"]
            result[currency] = result.get(currency, Decimal(0)) + row["amount"]
    return {currency: f"{amount:.{scale}f}" for currency, amount in sorted(result.items())}


def validate(data: bytes, kind: str, source_id: str, digest: str,
             imported_at: str, modified_at: str, profile: str = PROFILE) -> list[dict]:
    if kind not in KINDS or not source_id.strip():
        raise DataError("Informe origem e tipo: synthetic, observed ou partial.")
    scale = profile_scale(profile)
    inspection = inspect_bytes(data, profile)
    if not inspection["supported"]:
        raise DataError(f"Formato {inspection['detected_format']} não suportado ou colunas ausentes: "
                        + ", ".join(inspection["missing_columns"]))
    reader = csv_reader(data)
    reader.fieldnames = canonical_headers(reader.fieldnames, profile)
    rows = []
    seen = set()
    try:
        for number, raw in enumerate(reader, start=2):
            try:
                if len(rows) >= 100_000:
                    raise DataError("Limite desta versão: 100.000 registros por arquivo.")
                if None in raw or any(value is None for value in raw.values()):
                    raise DataError("Quantidade de campos diferente do cabeçalho.")
                raw = {key: value.strip() for key, value in raw.items()}
                for field in ("lineItem/referenceNo", "lineItem/TenantId",
                              "lineItem/intervalUsageStart", "lineItem/intervalUsageEnd",
                              "product/service", "product/compartmentId", "cost/currencyCode"):
                    if not raw[field]:
                        raise DataError(f"Campo obrigatório vazio: {field}")
                correction = raw["lineItem/isCorrection"].lower()
                if correction != "false" or raw["lineItem/backReferenceNo"]:
                    raise DataError("Correção ou indicador inválido: este perfil exige isCorrection=false "
                                    "e backReferenceNo vazio. Arquivo inteiro recusado.")
                declared = raw.get("x_cloudscope/dataKind", "")
                if (kind == "synthetic" and declared != kind) or (declared and declared != kind):
                    raise DataError("Tipo declarado no arquivo difere do tipo solicitado.")
                start = parse_time(raw["lineItem/intervalUsageStart"])
                end = parse_time(raw["lineItem/intervalUsageEnd"])
                if datetime.fromisoformat(end) <= datetime.fromisoformat(start):
                    raise DataError("Fim do intervalo deve ser posterior ao início.")
                currency = raw["cost/currencyCode"]
                if not re.fullmatch(r"[A-Z]{3}", currency):
                    raise DataError("Moeda deve conter três letras maiúsculas; não há conversão cambial.")
                row = dict(zip(COLUMNS[:11], (
                    raw["lineItem/referenceNo"], raw["lineItem/TenantId"], start, end,
                    raw["product/service"], raw["product/compartmentId"],
                    raw["product/compartmentName"] or None, raw["product/region"] or None,
                    raw["product/resourceId"] or None, currency, parse_amount(raw["cost/myCost"], scale),
                )))
                key = (row["tenant_id"], row["reference_no"])
                if key in seen:
                    raise DataError("Referência repetida no próprio arquivo.")
                seen.add(key)
                # Extras entram na assinatura: não ignorar uma alteração silenciosa de metadados.
                signature = {**row, "amount": f"{row['amount']:.{scale}f}",
                             "extra": {k: v for k, v in raw.items() if k not in REQUIRED
                                       and k != "x_cloudscope/dataKind"}}
                row_hash = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
                row.update(data_kind=kind, source_id=source_id, import_hash=digest,
                           row_hash=row_hash, imported_at=imported_at,
                           source_file_modified_at=modified_at)
                rows.append(row)
            except DataError as exc:
                raise DataError(f"Linha {number}: {exc}") from exc
    except csv.Error as exc:
        raise DataError(f"CSV malformado próximo da linha {reader.line_num}.") from exc
    if not rows:
        raise DataError("Arquivo sem registros; ausência de dados não é custo zero.")
    if len({row["tenant_id"] for row in rows}) != 1:
        raise DataError("Use uma única tenancy por arquivo e por base local.")
    return rows


def load_manifest(store: Path) -> dict | None:
    path = store / "manifest.json"
    if not path.exists():
        return None
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("version") != 1 or manifest.get("profile") not in (*CSV_PROFILES, "oci-usage-api-v1"):
        raise DataError("Versão de manifesto incompatível.")
    return manifest


def active_paths(store: Path, manifest: dict) -> list[str]:
    paths = []
    for entry in manifest["imports"]:
        if entry.get("active", True) is False:
            continue
        if entry["parquet"] is not None:
            path = (store / entry["parquet"]).resolve()
            if not path.is_relative_to(store.resolve()) or not path.is_file():
                raise DataError("Parquet ativo ausente ou fora da base. Restaure a cópia local.")
            paths.append(str(path))
    return paths


@contextmanager
def writer_lock(store: Path):
    store.mkdir(parents=True, exist_ok=True)
    lock = store / ".write.lock"
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise DataError("Outra importação está ativa ou deixou .write.lock; consulte a solução documentada.") from exc
    try:
        with os.fdopen(descriptor, "w") as stream:
            stream.write(str(os.getpid()))
        yield
    finally:
        lock.unlink(missing_ok=True)


def import_file(path: Path, store: Path, *, source_id: str, kind: str, profile: str = PROFILE) -> dict:
    scale = profile_scale(profile)
    if kind != "synthetic":
        root = Path(__file__).resolve().parents[2]
        target = store.resolve()
        if target.is_relative_to(root) and not target.is_relative_to(root / "data"):
            raise DataError("Base real deve ficar em data/, fora dos arquivos públicos.")
    data = read_source(path)
    digest = hashlib.sha256(data).hexdigest()
    now = stamp()
    modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
    rows = validate(data, kind, source_id, digest, now, modified, profile)
    with writer_lock(store):
        manifest = load_manifest(store)
        if manifest is not None and manifest["profile"] != profile:
            raise DataError("Esta base usa outra fonte/formato. Importe CSV em uma pasta separada.")
        identity = {"source_id": source_id, "data_kind": kind, "tenant_id": rows[0]["tenant_id"]}
        if manifest is None:
            manifest = {"version": 1, "profile": profile, **identity, "imports": []}
            if profile != PROFILE:
                manifest.update(precision_scale=scale, source_type="OCI_COST_REPORT", fact_grain="SOURCE_LINE")
        elif any(manifest[key] != value for key, value in identity.items()):
            raise DataError("Base vinculada a outra origem, tenancy ou tipo. Use outra pasta de dados.")
        for previous in manifest["imports"]:
            if previous["sha256"] == digest:
                return {"status": "already_imported", "sha256": digest, "added_rows": 0,
                        "source_totals": totals(rows, scale)}
        with duckdb.connect(":memory:") as connection:
            existing = {}
            paths = active_paths(store, manifest)
            if paths:
                existing = {(tenant, ref): signature for tenant, ref, signature in
                            connection.read_parquet(paths).project("tenant_id, reference_no, row_hash").fetchall()}
            new_rows, duplicates = [], []
            for row in rows:
                old = existing.get((row["tenant_id"], row["reference_no"]))
                if old is None:
                    new_rows.append(row)
                elif old == row["row_hash"]:
                    duplicates.append(row)
                else:
                    raise DataError("Referência já importada com conteúdo diferente. "
                                    "Não será substituída nem somada; revise a correção da fonte.")
            parquet_relative = None
            temporary = store / f".pending-{uuid.uuid4().hex}.parquet"
            pending_manifest = store / f".manifest-{uuid.uuid4().hex}.tmp"
            try:
                if new_rows:
                    schema = SCHEMA if scale == 8 else SCHEMA.replace("DECIMAL(28,8)", "DECIMAL(38,18)")
                    connection.execute(f"CREATE TABLE pending ({schema})")
                    placeholders = ",".join("?" for _ in COLUMNS)
                    connection.executemany(f"INSERT INTO pending VALUES ({placeholders})",
                                           [[row[col] for col in COLUMNS] for row in new_rows])
                    connection.sql("SELECT * FROM pending").write_parquet(str(temporary), compression="zstd")
                    readback = connection.read_parquet(str(temporary))
                    count = readback.count("*").fetchall()[0][0]
                    actual = {currency: f"{amount:.{scale}f}" for currency, amount in
                              readback.aggregate("currency, sum(amount) AS total", "currency").fetchall()}
                    if count != len(new_rows) or actual != totals(new_rows, scale):
                        raise DataError("Reconciliação CSV/Parquet falhou. Manifesto anterior preservado.")
                    parquet_relative = f"parquet/{digest}.parquet"
                    final = store / parquet_relative
                    final.parent.mkdir(exist_ok=True)
                    os.replace(temporary, final)
                raw_path = store / "raw" / f"{digest}.csv"
                raw_path.parent.mkdir(exist_ok=True)
                raw_path.write_bytes(data)
                entry = {"sha256": digest, "file_name": path.name, "imported_at": now,
                         "source_file_modified_at": modified, "raw": f"raw/{digest}.csv",
                         "parquet": parquet_relative, "source_rows": len(rows),
                         "added_rows": len(new_rows), "duplicate_rows": len(duplicates),
                         "source_totals": totals(rows, scale), "added_totals": totals(new_rows, scale),
                         "duplicate_totals": totals(duplicates, scale)}
                manifest["imports"].append(entry)
                manifest["updated_at"] = now
                pending_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
                os.replace(pending_manifest, store / "manifest.json")
            finally:
                temporary.unlink(missing_ok=True)
                pending_manifest.unlink(missing_ok=True)
    return {"status": "imported", **entry}


def summary(store: Path) -> dict:
    manifest = load_manifest(store)
    if manifest is None:
        return {"status": "no_data", "rows": None, "totals": None}
    paths = active_paths(store, manifest)
    with duckdb.connect(":memory:") as connection:
        costs = connection.read_parquet(paths)
        count = costs.count("*").fetchall()[0][0]
        scale = 18 if manifest["profile"] in ("oci-usage-api-v1", "oci-proprietary-v2") else 8
        amounts = {currency: f"{amount:.{scale}f}" for currency, amount in
                   costs.aggregate("currency, sum(amount) AS total", "currency").fetchall()}
        # Converter no motor evita depender da base IANA do Windows no Python.
        start, end = costs.aggregate("min(usage_start) AT TIME ZONE 'UTC', "
                                     "max(usage_end) AT TIME ZONE 'UTC'").fetchall()[0]
    return {"status": "available", "profile": manifest["profile"], "kind": manifest["data_kind"],
            "source_id": manifest["source_id"], "rows": count, "totals": amounts,
            "usage_start": start.replace(tzinfo=timezone.utc).isoformat(),
            "usage_end": end.replace(tzinfo=timezone.utc).isoformat(),
            "updated_at": manifest["updated_at"], "coverage": "only_imported_intervals",
            "complete_through": None, "imports": len(manifest["imports"])}
