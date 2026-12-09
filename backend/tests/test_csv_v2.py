import csv
import gzip
import hashlib
import io
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from cloudscope.analytics import dashboard
from cloudscope.csv_audit import audit_capture, audit_file
from cloudscope.demo import generate
from cloudscope.formats import DataError, inspect_file
from cloudscope.ingest import import_file, parse_amount, summary


class CsvV2Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cloudscope-csv-v2-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = Path(generate(self.root / "demo")["csv"])
        with source.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))[:2]
        aliases = {"lineItem/TenantId": "lineItem/tenantId", "lineItem/backReferenceNo": "lineItem/backreferenceNo"}
        self.rows = [{aliases.get(k, k): v for k, v in row.items() if not k.startswith("x_cloudscope/")} for row in rows]
        self.rows[0]["cost/myCost"] = "1.123456789012"
        self.rows[1]["cost/myCost"] = "-0.000000000001"
        self.file = self.write(self.rows)
        self.store = self.root / "store"

    def write(self, rows, name="source.csv", headers=None):
        text = io.StringIO(newline="")
        writer = csv.DictWriter(text, fieldnames=headers or list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        path = self.root / name
        path.write_text(text.getvalue(), encoding="utf-8", newline="")
        return path

    def ingest(self, file=None, **kwargs):
        return import_file(file or self.file, self.store, source_id="ficticio-v2", kind="partial",
                           profile=kwargs.get("profile", "oci-proprietary-v2"))

    def test_aliases_precision_roundtrip_metadata_and_idempotence(self):
        original = self.file.read_bytes()
        result = self.ingest()
        self.assertEqual(result["source_totals"], {"USD": "1.123456789011000000"})
        self.assertEqual(summary(self.store)["totals"], result["source_totals"])
        view = dashboard(self.store)
        self.assertEqual(view["metadata"]["precision_scale"], 18)
        self.assertEqual(view["summary"]["total"], "1.123456789011000000")
        self.assertEqual(view["records"][0]["amount"], "1.123456789012000000")
        manifest = (self.store / "manifest.json").read_bytes()
        compressed = self.root / "source.csv.gz"
        compressed.write_bytes(gzip.compress(original))
        self.assertEqual(self.ingest(compressed)["status"], "already_imported")
        self.assertEqual((self.store / "manifest.json").read_bytes(), manifest)
        self.assertEqual(self.file.read_bytes(), original)

    def test_v1_stays_strict_and_profile_mixing_is_rejected(self):
        self.assertFalse(inspect_file(self.file)["supported"])
        self.assertTrue(inspect_file(self.file, "oci-proprietary-v2")["supported"])
        self.ingest()
        file = Path(generate(self.root / "other-demo")["csv"])
        with self.assertRaisesRegex(DataError, "outra fonte"):
            import_file(file, self.store, source_id="ficticio-v2", kind="synthetic")

    def test_ambiguous_headers_are_rejected_even_with_equal_values(self):
        for row in self.rows:
            row["lineItem/TenantId"] = row["lineItem/tenantId"]
        with self.assertRaisesRegex(DataError, "ambíguos"):
            self.ingest(self.write(self.rows))

    def test_decimal_limit_is_exact_and_never_rounded(self):
        exact = "99999999999999999999.999999999999999999"
        self.assertEqual(parse_amount(exact, 18), Decimal(exact))
        for text in ("0.0000000000000000001", "1e-12", "", "NaN", "100000000000000000000"):
            with self.subTest(text=text), self.assertRaises(DataError):
                parse_amount(text, 18)

    def test_missing_currency_even_for_zero_and_corrections_do_not_publish(self):
        for change in ({"cost/currencyCode": "", "cost/myCost": "0.000000000000"},
                       {"lineItem/isCorrection": "true", "lineItem/backreferenceNo": "prior"}):
            rows = [dict(self.rows[0], **change)]
            with self.subTest(change=change), self.assertRaises(DataError):
                self.ingest(self.write(rows))
            self.assertFalse((self.store / "manifest.json").exists())

    def capture(self, rows=None):
        source = self.write(rows or self.rows)
        folder = self.root / "capture"
        folder.mkdir()
        raw = gzip.compress(source.read_bytes())
        (folder / "report-00.csv.gz").write_bytes(raw)
        tenant = self.rows[0]["lineItem/tenantId"]
        meta = {"version": 1, "source_type": "OCI_COST_REPORT_CAPTURE", "scope": "tenancy",
                "account_hash": hashlib.sha256(tenant.encode()).hexdigest(),
                "files": [{"file": "report-00.csv.gz", "sha256": hashlib.sha256(raw).hexdigest()}]}
        path = folder / "capture.local.json"
        path.write_text(json.dumps(meta), encoding="utf-8")
        return path

    def test_independent_audit_keeps_missing_currency_and_proves_rejection(self):
        self.rows[1]["cost/currencyCode"] = ""
        self.rows[1]["cost/myCost"] = "0.000000000000"
        result = audit_capture(self.capture())
        item = result["results"][0]
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(item["error_counts"], {"missing_currency": 1})
        self.assertEqual(item["rows"], 2)
        self.assertEqual(item["totals"]["__missing_currency__"], "0.000000000000000000")
        self.assertTrue(item["exact_row_roundtrip"])
        self.assertTrue(item["csv_parquet_totals_match"])
        self.assertFalse(item["import_test"]["manifest_published"])

    def test_clean_capture_reconciles_and_reimport_has_no_duplicates(self):
        result = audit_capture(self.capture())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["results"][0]["totals"], {"USD": "1.123456789011000000"})
        self.assertTrue(result["results"][0]["import_test"]["repeat_without_duplicates"])
        with self.assertRaisesRegex(DataError, "já tem uma auditoria"):
            audit_capture(self.root / "capture/capture.local.json")

    def test_capture_corruption_and_other_account_fail_before_audit(self):
        path = self.capture()
        with self.assertRaisesRegex(DataError, "outra conta"):
            audit_capture(path, "0" * 64)
        (path.parent / "report-00.csv.gz").write_bytes(b"changed")
        with self.assertRaisesRegex(DataError, "Hash"):
            audit_capture(path)
        self.assertFalse((path.parent / "validation").exists())

    def test_correction_branches_are_reported_without_applying_or_discarding_rows(self):
        original = dict(self.rows[0], **{"cost/myCost": "0.000000000000", "cost/currencyCode": ""})
        back = original["lineItem/referenceNo"]
        correction1 = dict(original, **{"lineItem/referenceNo": "correction-1", "lineItem/isCorrection": "true",
                                       "lineItem/backreferenceNo": back})
        correction2 = dict(correction1, **{"lineItem/referenceNo": "correction-2", "cost/currencyCode": "USD",
                                          "cost/myCost": "1.123456789012"})
        result = audit_capture(self.capture([original, correction1, correction2]))
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["results"][0]["rows"], 3)
        self.assertEqual(result["correction_analysis"]["backreferences_resolved"], 2)
        self.assertEqual(result["correction_analysis"]["references_with_multiple_children"], 1)
        self.assertFalse(result["correction_analysis"]["corrections_applied_to_financial_totals"])

    def test_missing_amount_is_preserved_as_unknown_and_totals_are_not_claimed_complete(self):
        self.rows[1]["cost/myCost"] = ""
        result = audit_capture(self.capture())
        item = result["results"][0]
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(item["rows"], 2)
        self.assertEqual(item["monetary_rows_compared"], 1)
        self.assertFalse(item["totals_cover_all_rows"])
        self.assertEqual(item["error_counts"]["invalid_amount"], 1)
        self.assertFalse(item["import_test"]["manifest_published"])

    def test_correction_cycle_is_detected_and_never_published(self):
        for index, row in enumerate(self.rows):
            row['lineItem/isCorrection'] = 'true'
            row['lineItem/backreferenceNo'] = self.rows[1-index]['lineItem/referenceNo']
        result = audit_capture(self.capture())
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['correction_analysis']['cycles_detected'], 1)
        self.assertFalse(result['results'][0]['import_test']['manifest_published'])
