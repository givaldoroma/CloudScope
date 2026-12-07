"""Coletas OCI somente leitura; credenciais nunca saem deste processo."""

import hashlib
import json
import logging
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

GROUPS = ["service", "region", "compartmentId"]
MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 100_000


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def safe_error(exc):
    status = getattr(exc, "status", None)
    code = getattr(exc, "code", None)
    return {"status": "failed", "http_status": status if isinstance(status, int) else None,
            "code": code if isinstance(code, str) and code.replace("_", "").isalnum() else type(exc).__name__,
            "detail": "Consulta indisponível; erro não equivale a ausência de dados."}


class OCIReader:
    def __init__(self, config_file: Path, profile: str):
        import oci
        self.oci = oci
        # Não habilitar logs HTTP: eles podem carregar identificadores privados.
        logging.getLogger("oci").setLevel(logging.CRITICAL)
        config = oci.config.from_file(str(config_file), profile)
        self.tenancy = config["tenancy"]
        self.region = config["region"]
        self.account_hash = hashlib.sha256(self.tenancy.encode()).hexdigest()
        if config.get("security_token_file"):
            token = Path(config["security_token_file"]).expanduser().read_text(encoding="utf-8").strip()
            key = oci.signer.load_private_key_from_file(config["key_file"])
            self.signer = oci.auth.signers.SecurityTokenSigner(token, key)
        else:
            oci.config.validate_config(config)
            self.signer = oci.signer.Signer(config["tenancy"], config["user"], config["fingerprint"], config["key_file"])
        self.regions = []
        self.compartments = []
        self.home_region = None
        self.operations = []

    def client(self, kind, region):
        return kind({"region": region}, signer=self.signer, timeout=(10, 30),
                    retry_strategy=self.oci.retry.NoneRetryStrategy())

    def discover(self):
        identity = self.client(self.oci.identity.IdentityClient, self.region)
        try:
            subscriptions = self.oci.pagination.list_call_get_all_results(identity.list_region_subscriptions, self.tenancy).data
            self.regions = [{"region": item.region_name, "home": item.is_home_region, "status": item.status} for item in subscriptions]
            homes = [item["region"] for item in self.regions if item["home"]]
            if len(homes) != 1:
                raise ValueError("Home region não determinada de forma única.")
            self.home_region = homes[0]
            self.operations.append({"operation": "ListRegionSubscriptions", "region": self.region, "status": "passed"})
        except Exception as exc:
            self.operations.append({"operation": "ListRegionSubscriptions", "region": self.region, **safe_error(exc)})
            raise
        identity = self.client(self.oci.identity.IdentityClient, self.home_region)
        try:
            response = self.oci.pagination.list_call_get_all_results(identity.list_compartments, self.tenancy,
                compartment_id_in_subtree=True, access_level="ACCESSIBLE")
            self.compartments = [{"id": item.id, "name": item.name, "parent_id": item.compartment_id,
                                  "state": item.lifecycle_state} for item in response.data]
            self.operations.append({"operation": "ListCompartments", "region": self.home_region,
                                    "status": "passed", "access_level": "ACCESSIBLE", "returned": len(self.compartments)})
        except Exception as exc:
            self.operations.append({"operation": "ListCompartments", "region": self.home_region, **safe_error(exc)})
        return self.coverage()

    def coverage(self):
        return {"checked_at": utc_now(), "account_hash": self.account_hash,
                "home_region": self.home_region, "subscribed_regions": self.regions,
                "compartments": self.compartments, "operations": self.operations,
                "inventory_queried": False,
                "note": "Regiões inscritas e compartimentos IAM acessíveis não comprovam acesso a todos os serviços."}

    def check_cost_reports(self):
        if not self.home_region:
            raise ValueError("Execute a descoberta de regiões primeiro.")
        storage = self.client(self.oci.object_storage.ObjectStorageClient, self.home_region)
        try:
            response = storage.list_objects("bling", self.tenancy, prefix="reports/cost-csv", limit=1)
            status = {"status": "passed", "listed": len(response.data.objects)}
        except Exception as exc:
            status = safe_error(exc)
        self.operations.append({"operation": "CostReportListObjects", "region": self.home_region, **status})
        return status

    def query_costs(self, day: date, output: Path, groups=None):
        try:
            return self._query_costs(day, output, groups)
        except Exception as exc:
            self.operations.append({"operation": "RequestSummarizedUsages", "region": self.home_region,
                                    "day": day.isoformat(), "groups": GROUPS if groups is None else groups,
                                    **safe_error(exc)})
            raise

    def _query_costs(self, day: date, output: Path, groups=None):
        if not self.home_region:
            raise ValueError("Execute a descoberta antes de consultar custos.")
        selected_groups = GROUPS if groups is None else groups
        if selected_groups not in (GROUPS, ["service"]):
            raise ValueError("Agrupamento de consulta não autorizado pelo coletor.")
        end = day + timedelta(days=1)
        body = self.oci.usage_api.models.RequestSummarizedUsagesDetails(
            tenant_id=self.tenancy, time_usage_started=datetime.combine(day, datetime.min.time(), timezone.utc),
            time_usage_ended=datetime.combine(end, datetime.min.time(), timezone.utc), granularity="DAILY",
            query_type="COST", group_by=selected_groups, is_aggregate_by_time=False,
            compartment_depth=6 if "compartmentId" in selected_groups else None)
        client = self.client(self.oci.usage_api.UsageapiClient, self.home_region)
        output.mkdir(parents=True, exist_ok=True)
        pages = []
        page = None
        seen = set()
        row_count = 0
        byte_count = 0
        for index in range(100):
            params = {"limit": 1000}
            if page:
                params["page"] = page
            # O mesmo SDK/endpoint da operação gerada, retornando o JSON bruto para
            # preservar decimais sem desserializar computedAmount em float.
            response = client.base_client.call_api("/usage", "POST", query_params=params,
                header_params={"accept": "application/json", "content-type": "application/json"},
                body=body, response_type="stream", operation_name="request_summarized_usages")
            chunks = []
            try:
                for chunk in response.data.iter_content(chunk_size=65536):
                    byte_count += len(chunk)
                    if byte_count > MAX_BYTES:
                        raise ValueError("Consulta excedeu 32 MiB. Use um período/escopo menor.")
                    chunks.append(chunk)
            finally:
                response.data.close()
            raw = b"".join(chunks)
            parsed = json.loads(raw, parse_float=Decimal)
            if not isinstance(parsed.get("items"), list):
                raise ValueError("Formato da resposta de custos não reconhecido.")
            row_count += len(parsed["items"])
            if row_count > MAX_ROWS:
                raise ValueError("Consulta excedeu 100.000 agrupamentos.")
            filename = f"page-{index:03d}.json"
            (output / filename).write_bytes(raw)
            pages.append({"file": filename, "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(parsed["items"])})
            page = response.headers.get("opc-next-page")
            if not page:
                break
            if page in seen:
                raise ValueError("Token de paginação repetido; captura recusada.")
            seen.add(page)
        else:
            raise ValueError("Limite de paginação excedido; captura não será publicada.")
        self.operations.append({"operation": "RequestSummarizedUsages", "region": self.home_region,
                                "status": "passed", "day": day.isoformat(), "rows": row_count, "groups": selected_groups})
        return {"pages": pages, "rows": row_count, "groups": selected_groups}
