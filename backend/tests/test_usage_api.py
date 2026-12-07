import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloudscope.analytics import dashboard
from cloudscope.demo import generate
from cloudscope.formats import DataError
from cloudscope.ingest import import_file, load_manifest, summary
from cloudscope.usage_api import GROUPS, import_snapshot


class UsageSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="cloudscope-snapshot-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.store = self.root / "store"
        self.sequence = 0

    def capture(self, amount="1.123456789012", currency="USD", day="2026-01-05", second=None,
                reference_amount=None, forecast=False, compartment="demo-compartment"):
        self.sequence += 1
        folder = self.root / f"capture-{self.sequence}"
        folder.mkdir()
        tenant = "ocid1.tenancy.oc1..ficticio"
        account_hash = hashlib.sha256(tenant.encode()).hexdigest()
        from datetime import date, timedelta
        end = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        item = {"timeUsageStarted": day + "T00:00:00Z", "timeUsageEnded": end + "T00:00:00Z",
                "service": "Compute", "region": "sa-saopaulo-1", "compartmentId": compartment,
                "computedAmount": amount, "currency": currency, "isForecast": forecast}
        items = [item]
        if second is not None:
            items.append({**item, "service": "Database", "computedAmount": second})
        from decimal import Decimal
        total = str(Decimal(amount) + (Decimal(second) if second is not None else 0))
        reference = [{**item, "computedAmount": reference_amount if reference_amount is not None else total}]
        pages = []
        for name, groups, rows in (("groups.json", GROUPS, items), ("reference.json", ["service"], reference)):
            raw = json.dumps({"groupBy": groups, "items": rows}).encode()
            (folder / name).write_bytes(raw)
            pages.append({"file": name, "sha256": hashlib.sha256(raw).hexdigest(), "rows": len(rows)})
        meta = {"version": 1, "source_type": "OCI_USAGE_API", "scope": "tenancy", "day": day,
                "tenant_id": tenant, "account_hash": account_hash, "query_type": "COST", "granularity": "DAILY",
                "groups": GROUPS, "data_kind": "partial", "sdk_version": "ficticio",
                "collected_at": "2026-01-08T00:00:00Z", "home_region": "sa-saopaulo-1",
                "pages": [pages[0]], "reference_pages": [pages[1]]}
        (folder / "capture.json").write_text(json.dumps(meta), encoding="utf-8")
        (folder / "coverage.json").write_text(json.dumps({"account_hash": account_hash,
            "home_region": "sa-saopaulo-1", "subscribed_regions": [{"region": "sa-saopaulo-1", "home": True, "status": "READY"}],
            "compartments": [{"id": "demo-compartment", "name": "Laboratório fictício", "state": "ACTIVE"}],
            "operations": []}), encoding="utf-8")
        return folder

    def test_exact_precision_18_and_dashboard_metadata(self):
        result = import_snapshot(self.capture(), self.store)
        self.assertEqual(result["totals"], {"USD": "1.123456789012000000"})
        self.assertEqual(summary(self.store)["totals"], result["totals"])
        data = dashboard(self.store)
        self.assertEqual(data["summary"]["total"], "1.123456789012000000")
        self.assertEqual(data["metadata"]["kind"], "partial")
        self.assertEqual(data["metadata"]["source_type"], "OCI_USAGE_API")
        self.assertEqual(data["metadata"]["precision_scale"], 18)
        self.assertIsNone(data["metadata"]["complete_through"])
        self.assertIsNone(data["records"][0]["resource_id"])
        self.assertEqual(data["records"][0]["compartment_name"], "Laboratório fictício")

    def test_repeat_has_no_new_rows_or_revision(self):
        import_snapshot(self.capture(), self.store)
        before = (self.store / "manifest.json").read_bytes()
        result = import_snapshot(self.capture(), self.store)
        self.assertEqual(result["status"], "already_current")
        self.assertEqual((self.store / "manifest.json").read_bytes(), before)
        self.assertEqual(summary(self.store)["rows"], 1)

    def test_revision_replaces_same_day_and_old_files_are_immutable(self):
        import_snapshot(self.capture("10"), self.store)
        initial = load_manifest(self.store)["imports"][0]
        original = (self.store / initial["parquet"]).read_bytes()
        changed = import_snapshot(self.capture("7.25"), self.store)
        self.assertTrue(changed["new_revision"])
        self.assertEqual(summary(self.store)["totals"], {"USD": "7.250000000000000000"})
        self.assertEqual((self.store / initial["parquet"]).read_bytes(), original)
        import_snapshot(self.capture("10"), self.store)
        manifest = load_manifest(self.store)
        self.assertEqual(sum(entry["active"] for entry in manifest["imports"]), 1)
        self.assertEqual(len({entry["parquet"] for entry in manifest["imports"]}), 3)
        self.assertEqual(summary(self.store)["totals"], {"USD": "10.000000000000000000"})
        self.assertEqual(summary(self.store)["rows"], 1)

    def test_different_days_append_and_are_filterable(self):
        import_snapshot(self.capture("2", day="2026-01-05"), self.store)
        import_snapshot(self.capture("3", day="2026-01-06"), self.store)
        self.assertEqual(summary(self.store)["totals"], {"USD": "5.000000000000000000"})
        self.assertEqual(summary(self.store)["rows"], 2)
        self.assertEqual(len(dashboard(self.store)["daily"]), 2)

    def test_currencies_are_not_combined_and_negative_preserved(self):
        import_snapshot(self.capture("-0.000000000001", "USD"), self.store)
        import_snapshot(self.capture("3", "BRL", day="2026-01-06"), self.store)
        self.assertEqual(summary(self.store)["totals"], {"BRL": "3.000000000000000000", "USD": "-0.000000000001000000"})
        self.assertEqual(dashboard(self.store, currency="USD")["summary"]["total"], "-0.000000000001000000")

    def test_reconciliation_mismatch_preserves_previous(self):
        import_snapshot(self.capture("2"), self.store)
        before = (self.store / "manifest.json").read_bytes()
        with self.assertRaisesRegex(DataError, "referência"):
            import_snapshot(self.capture("8", reference_amount="7"), self.store)
        self.assertEqual((self.store / "manifest.json").read_bytes(), before)

    def test_forecast_and_excess_precision_are_refused(self):
        for capture in (self.capture(forecast=True), self.capture("0.0000000000000000001")):
            with self.assertRaises(DataError):
                import_snapshot(capture, self.store)
        self.assertIsNone(load_manifest(self.store))

    def test_missing_compartment_remains_null_and_filterable(self):
        import_snapshot(self.capture(compartment=None), self.store)
        result = dashboard(self.store, compartment="__unknown__")
        self.assertEqual(result["summary"]["rows"], 1)
        self.assertEqual(result["summary"]["compartment_count"], 0)
        self.assertIsNone(result["records"][0]["compartment_id"])

    def test_page_tampering_is_rejected(self):
        capture = self.capture()
        (capture / "groups.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(DataError, "integridade"):
            import_snapshot(capture, self.store)

    def test_missing_amount_is_not_zero_and_extra_files_are_not_copied(self):
        capture = self.capture()
        (capture / 'accidental-secret.pem').write_text('FAKE_SECRET_NOT_FOR_COPY', encoding='utf-8')
        import_snapshot(capture, self.store)
        raw = self.store / load_manifest(self.store)['imports'][0]['raw']
        self.assertFalse((raw / 'accidental-secret.pem').exists())
        capture = self.capture()
        path = capture / 'groups.json'
        payload = json.loads(path.read_text())
        payload['items'][0]['computedAmount'] = None
        content = json.dumps(payload).encode()
        path.write_bytes(content)
        meta = json.loads((capture / 'capture.json').read_text())
        meta['pages'][0]['sha256'] = hashlib.sha256(content).hexdigest()
        (capture / 'capture.json').write_text(json.dumps(meta), encoding='utf-8')
        with self.assertRaisesRegex(DataError, 'ausente'):
            import_snapshot(capture, self.store)

    def test_real_snapshot_cannot_be_written_into_frontend_public(self):
        repository = Path(__file__).resolve().parents[2]
        with self.assertRaisesRegex(DataError, "arquivos públicos"):
            import_snapshot(self.capture(), repository / "frontend/public/private-test-store")
        self.assertFalse((repository / "frontend/public/private-test-store").exists())

    def test_sources_cannot_be_mixed_either_direction(self):
        sample = generate(self.root / "input")
        import_snapshot(self.capture(), self.store)
        with self.assertRaisesRegex(DataError, "outra fonte"):
            import_file(Path(sample["csv"]), self.store, source_id="demo-v1", kind="synthetic")
        other = self.root / "csv-store"
        import_file(Path(sample["csv"]), other, source_id="demo-v1", kind="synthetic")
        with self.assertRaisesRegex(DataError, "outra origem"):
            import_snapshot(self.capture(), other)

    def test_manifest_publish_failure_keeps_old_snapshot(self):
        import_snapshot(self.capture("2"), self.store)
        before = (self.store / "manifest.json").read_bytes()
        import os
        replace = os.replace

        def fail_manifest(source, destination):
            if Path(destination).name == "manifest.json":
                raise OSError("falha simulada")
            return replace(source, destination)

        with patch("cloudscope.usage_api.os.replace", side_effect=fail_manifest):
            with self.assertRaises(OSError):
                import_snapshot(self.capture("5"), self.store)
        self.assertEqual((self.store / "manifest.json").read_bytes(), before)
        self.assertEqual(summary(self.store)["totals"], {"USD": "2.000000000000000000"})


if __name__ == "__main__":
    unittest.main()
