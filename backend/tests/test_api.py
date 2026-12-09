import csv
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cloudscope.api import create_app
from cloudscope.demo import HEADERS, generate
from cloudscope.ingest import import_file


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix="cloudscope-api-")
        cls.root = Path(cls.directory.name)
        cls.store = cls.root / "store"
        cls.example = generate(cls.root / "input")
        import_file(Path(cls.example["csv"]), cls.store, source_id="demo-v1", kind="synthetic")
        cls.client = TestClient(create_app(cls.store, cls.root / "no-frontend"))

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.directory.cleanup()

    def test_health_and_no_writes_exposed(self):
        self.assertEqual(self.client.get("/api/health").json()["version"], "0.7.0")
        self.assertEqual(self.client.post("/api/dashboard").status_code, 405)
        self.assertEqual(self.client.get("/api/dashboard", headers={"Host": "attacker.example"}).status_code, 400)

    def test_total_exact_decimal_and_no_cache(self):
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        result = response.json()
        self.assertEqual(result["summary"]["rows"], 84)
        self.assertEqual(result["summary"]["total"], "1333.50000000")
        self.assertEqual(result["summary"]["days_with_records"], 7)
        self.assertEqual(len(result["records"]), 10)
        self.assertEqual(result["metadata"]["kind"], "synthetic")
        self.assertIsNone(result["metadata"]["complete_through"])
        self.assertNotIn("tenant_id", result["records"][0])

    def test_all_indicators_follow_combined_filters(self):
        response = self.client.get("/api/dashboard", params={"date_from": "2026-01-05", "date_to": "2026-01-06",
            "service": "Compute", "region": "sa-saopaulo-1", "compartment": "demo-compartment-0"}).json()
        self.assertEqual(response["summary"]["rows"], 2)
        self.assertEqual(response["summary"]["total"], "21.00000000")
        self.assertEqual(len(response["daily"]), 2)
        self.assertEqual(len(response["services"]), 1)
        self.assertEqual({row["service"] for row in response["records"]}, {"Compute"})
        self.assertEqual({row["region"] for row in response["records"]}, {"sa-saopaulo-1"})

    def test_date_end_is_inclusive_utc_and_missing_days_not_filled(self):
        data = self.client.get("/api/dashboard", params={"date_from": "2026-01-05", "date_to": "2026-01-05"}).json()
        self.assertEqual(data["summary"]["rows"], 12)
        self.assertEqual(data["summary"]["total"], "154.50000000")
        empty = self.client.get("/api/dashboard", params={"date_from": "2026-02-01"}).json()
        self.assertEqual(empty["status"], "no_matches")
        self.assertIsNone(empty["summary"]["total"])
        self.assertEqual(empty["daily"], [])

    def test_search_is_literal_and_affects_totals(self):
        result = self.client.get("/api/dashboard", params={"q": "demo-v1-0-0-0-0"}).json()
        self.assertEqual(result["summary"]["total"], "10.00000000")
        self.assertEqual(result["summary"]["rows"], 1)
        for query in ("' OR 1=1 --", "%", "_"):
            with self.subTest(query=query):
                self.assertEqual(self.client.get("/api/dashboard", params={"q": query}).json()["summary"]["rows"], 0)

    def test_pagination_is_stable_and_complete(self):
        references = []
        for page in range(1, 10):
            result = self.client.get("/api/dashboard", params={"page": page}).json()
            references.extend(row["reference_no"] for row in result["records"])
        self.assertEqual(len(references), 84)
        self.assertEqual(len(set(references)), 84)
        self.assertEqual(self.client.get("/api/dashboard", params={"page": 999}).json()["pagination"]["page"], 9)

    def test_invalid_params_rejected(self):
        for params in ({"page": 0}, {"page_size": 101}, {"date_from": "invalid"},
                       {"date_from": "2026-02-01", "date_to": "2026-01-01"},
                       {"currency": "BRL"}, {"currency": "usd"}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get("/api/dashboard", params=params).status_code, 422)

    def test_empty_store_is_not_zero(self):
        with TestClient(create_app(self.root / "empty", self.root / "no-frontend")) as client:
            data = client.get("/api/dashboard").json()
            self.assertEqual(data["status"], "no_data")
            self.assertIsNone(data["summary"])

    def test_corrupt_store_returns_clear_error_without_path(self):
        bad = self.root / "bad"
        bad.mkdir(exist_ok=True)
        (bad / "manifest.json").write_text("invalid", encoding="utf-8")
        with TestClient(create_app(bad, self.root / "no-frontend")) as client:
            response = client.get("/api/dashboard")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(str(bad), response.text)

    def test_currencies_never_mix_and_missing_region_is_filterable(self):
        with Path(self.example["csv"]).open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))[:2]
        rows[0]["cost/currencyCode"] = "BRL"
        rows[0]["product/region"] = ""
        file = self.root / "mixed.csv"
        with file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=HEADERS)
            writer.writeheader(); writer.writerows(rows)
        store = self.root / "mixed"
        import_file(file, store, source_id="mixed", kind="synthetic")
        with TestClient(create_app(store, self.root / "no-frontend")) as client:
            default = client.get("/api/dashboard").json()
            self.assertEqual(default["metadata"]["selected_currency"], "BRL")
            self.assertEqual(default["summary"]["total"], "10.00000000")
            usd = client.get("/api/dashboard", params={"currency": "USD"}).json()
            self.assertEqual(usd["summary"]["total"], "10.25000000")
            self.assertEqual(client.get("/api/dashboard", params={"region": "__unknown__"}).json()["summary"]["rows"], 1)


if __name__ == "__main__":
    unittest.main()
