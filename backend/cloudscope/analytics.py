"""Uma fotografia dos Parquets para todos os indicadores e filtros."""

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import duckdb

from .formats import DataError
from .ingest import active_paths, load_manifest

UNKNOWN = "__unknown__"
RECORD_SELECT = """
    reference_no,
    strftime(usage_start AT TIME ZONE 'UTC', '%Y-%m-%dT%H:%M:%S.%fZ') AS usage_start,
    strftime(usage_end AT TIME ZONE 'UTC', '%Y-%m-%dT%H:%M:%S.%fZ') AS usage_end,
    service, region, compartment_id, compartment_name, resource_id,
    currency, cast(amount AS VARCHAR) AS amount
"""


def dictionaries(cursor) -> list[dict]:
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def dashboard(store: Path, *, date_from: date | None = None, date_to: date | None = None,
              service: str | None = None, region: str | None = None,
              compartment: str | None = None, currency: str | None = None,
              q: str = "", page: int = 1, page_size: int = 10) -> dict:
    if date_from and date_to and date_from > date_to:
        raise DataError("A data inicial deve ser anterior ou igual à data final.")
    if page < 1 or not 1 <= page_size <= 100:
        raise DataError("Página deve ser positiva; tamanho entre 1 e 100.")
    manifest = load_manifest(store)
    if manifest is None:
        return {"status": "no_data", "metadata": None, "options": None,
                "summary": None, "daily": [], "services": [], "records": [],
                "pagination": {"page": 1, "page_size": page_size, "total": None, "pages": 0}}
    paths = active_paths(store, manifest)
    if not paths:
        raise DataError("Manifesto sem Parquet ativo.")
    version = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    with duckdb.connect(":memory:") as connection:
        connection.execute("SET TimeZone='UTC'")
        connection.read_parquet(paths).create_view("costs")
        options = {
            "services": [row[0] for row in connection.execute("SELECT DISTINCT service FROM costs ORDER BY 1").fetchall()],
            "regions": [row[0] for row in connection.execute("SELECT DISTINCT region FROM costs ORDER BY 1 NULLS LAST").fetchall()],
            "currencies": [row[0] for row in connection.execute("SELECT DISTINCT currency FROM costs ORDER BY 1").fetchall()],
            "compartments": dictionaries(connection.execute("""
                SELECT DISTINCT compartment_id AS id, compartment_name AS name
                FROM costs ORDER BY id, name
            """)),
        }
        first, last = connection.execute("""
            SELECT cast(min(usage_start) AS DATE)::VARCHAR,
                   cast(max(usage_start) AS DATE)::VARCHAR FROM costs
        """).fetchone()
        selected_currency = currency or options["currencies"][0]
        if selected_currency not in options["currencies"]:
            raise DataError("Moeda não encontrada nesta base. Selecione uma moeda disponível.")
        clauses, params = ["currency = ?"], [selected_currency]
        if date_from:
            clauses.append("usage_start >= cast(? AS TIMESTAMPTZ)")
            params.append(f"{date_from.isoformat()}T00:00:00Z")
        if date_to:
            if date_to == date.max:
                raise DataError("Data final fora do intervalo suportado.")
            clauses.append("usage_start < cast(? AS TIMESTAMPTZ)")
            params.append(f"{(date_to + timedelta(days=1)).isoformat()}T00:00:00Z")
        for column, value in (("service", service), ("region", region), ("compartment_id", compartment)):
            if value:
                if column in ("region", "compartment_id") and value == UNKNOWN:
                    clauses.append(f"{column} IS NULL")
                else:
                    clauses.append(f"{column} = ?")
                    params.append(value)
        if q.strip():
            clauses.append("contains(lower(concat_ws(' ', reference_no, service, region, "
                           "compartment_name, compartment_id, resource_id)), lower(?))")
            params.append(q.strip())
        where = " WHERE " + " AND ".join(clauses)
        aggregate = dictionaries(connection.execute("""
            SELECT count(*) AS rows, cast(sum(amount) AS VARCHAR) AS total,
                   count(DISTINCT service) AS service_count,
                   count(DISTINCT region) AS region_count,
                   count(DISTINCT compartment_id) AS compartment_count,
                   count(DISTINCT cast(usage_start AS DATE)) AS days_with_records
            FROM costs
        """ + where, params))[0]
        total_rows = aggregate["rows"]
        pages = (total_rows + page_size - 1) // page_size
        selected_page = min(page, max(1, pages))
        records = dictionaries(connection.execute(
            f"SELECT {RECORD_SELECT} FROM costs" + where
            + " ORDER BY usage_start, reference_no LIMIT ? OFFSET ?",
            [*params, page_size, (selected_page - 1) * page_size]))
        daily = dictionaries(connection.execute("""
            SELECT cast(usage_start AS DATE)::VARCHAR AS date,
                   cast(sum(amount) AS VARCHAR) AS amount, count(*) AS rows
            FROM costs
        """ + where + " GROUP BY 1 ORDER BY 1", params))
        services = dictionaries(connection.execute("""
            SELECT service, cast(sum(amount) AS VARCHAR) AS amount, count(*) AS rows
            FROM costs
        """ + where + " GROUP BY service ORDER BY sum(amount) DESC, service", params))
    return {
        "status": "available" if total_rows else "no_matches",
        "metadata": {"kind": manifest["data_kind"], "source_id": manifest["source_id"],
                     "profile": manifest["profile"], "version": version,
                     "updated_at": manifest["updated_at"], "date_min": first, "date_max": last,
                     "coverage": "only_imported_intervals", "complete_through": None,
                     "selected_currency": selected_currency,
                     "source_type": manifest.get("source_type", "OCI_COST_REPORT"),
                     "precision_scale": manifest.get("precision_scale", 8),
                     "fact_grain": manifest.get("fact_grain", "SOURCE_LINE"),
                     "connection": manifest.get("connection")},
        "options": options, "summary": aggregate, "daily": daily,
        "services": services, "records": records,
        "pagination": {"page": selected_page, "page_size": page_size, "total": total_rows, "pages": pages},
    }


def snapshot(store: Path) -> dict:
    """Snapshot local da mesma fotografia; rota sem caminho escolhido pelo cliente."""
    result = dashboard(store, page_size=100)
    if result["metadata"] is None:
        return result
    # Usado somente pelo exportador fictício com 84 registros.
    if result["pagination"]["total"] > 100:
        raise DataError("Snapshot estático limitado ao conjunto fictício de até 100 registros.")
    return result
