"""Gera somente dados fictícios, com conteúdo estável entre execuções."""

import csv
import gzip
import io
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

HEADERS = [
    "lineItem/referenceNo", "lineItem/TenantId",
    "lineItem/intervalUsageStart", "lineItem/intervalUsageEnd",
    "product/service", "product/compartmentId", "product/compartmentName",
    "product/region", "product/resourceId", "cost/myCost", "cost/currencyCode",
    "lineItem/isCorrection", "lineItem/backReferenceNo", "x_cloudscope/dataKind",
]


def generate(directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=HEADERS, lineterminator="\n")
    writer.writeheader()
    total = Decimal(0)
    for day in range(7):
        for svc, service in enumerate(("Compute", "Object Storage", "Database")):
            for reg, region in enumerate(("sa-saopaulo-1", "us-ashburn-1")):
                for comp, compartment in enumerate(("demo-laboratorio", "demo-aplicacao")):
                    start = datetime(2026, 1, 5, svc, tzinfo=timezone.utc) + timedelta(days=day)
                    cost = Decimal(1000 + day * 100 + svc * 250 + reg * 50 + comp * 25) / 100
                    total += cost
                    writer.writerow(dict(zip(HEADERS, (
                        f"demo-v1-{day}-{svc}-{reg}-{comp}", "demo-tenancy-ficticia",
                        start.isoformat(), (start + timedelta(hours=1)).isoformat(), service,
                        f"demo-compartment-{comp}", compartment, region,
                        f"demo-resource-{svc}-{reg}-{comp}", f"{cost:.8f}", "USD",
                        "false", "", "synthetic",
                    ))))
    content = output.getvalue().encode("utf-8")
    csv_path = directory / "oci-demo-v1.csv"
    gz_path = directory / "oci-demo-v1.csv.gz"
    for path, payload in ((csv_path, content), (gz_path, gzip.compress(content, mtime=0))):
        if path.exists() and path.read_bytes() != payload:
            raise ValueError(f"Arquivo diferente já existe: {path}. Use outra pasta; nada será sobrescrito.")
    if not csv_path.exists():
        csv_path.write_bytes(content)
    if not gz_path.exists():
        gz_path.write_bytes(gzip.compress(content, mtime=0))
    return {"kind": "synthetic", "rows": 84, "totals": {"USD": f"{total:.8f}"},
            "csv": str(csv_path), "csv_gz": str(gz_path)}
