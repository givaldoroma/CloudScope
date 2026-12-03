import csv
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb

from cloudscope.demo import HEADERS, generate
from cloudscope.formats import DataError, inspect_file
from cloudscope.ingest import import_file, load_manifest, summary, writer_lock


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="cloudscope-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.input = self.root / "input"
        self.store = self.root / "store"
        self.generated = generate(self.input)
        self.csv = Path(self.generated["csv"])
        with self.csv.open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))

    def write(self, rows, name="changed.csv", headers=None):
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=headers or HEADERS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        path = self.input / name
        path.write_text(output.getvalue(), encoding="utf-8", newline="")
        return path

    def ingest(self, path=None, **overrides):
        options = {"source_id": "demo-v1", "kind": "synthetic", **overrides}
        return import_file(path or self.csv, self.store, **options)

    def test_demo_reproducible_and_inspected(self):
        before = self.csv.read_bytes()
        compressed = Path(self.generated["csv_gz"]).read_bytes()
        generate(self.input)
        self.assertEqual(self.csv.read_bytes(), before)
        self.assertEqual(Path(self.generated["csv_gz"]).read_bytes(), compressed)
        self.assertEqual(gzip.decompress(compressed), before)
        self.assertTrue(inspect_file(self.csv)["supported"])
        self.assertEqual(self.generated["totals"], {"USD": "1333.50000000"})

    def test_demo_never_overwrites_different_input(self):
        self.csv.write_text("arquivo do usuário", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "sobrescrito"):
            generate(self.input)
        self.assertEqual(self.csv.read_text(encoding="utf-8"), "arquivo do usuário")

    def test_round_trip_reconciles_decimal_and_metadata(self):
        result = self.ingest()
        self.assertEqual(result["source_totals"], {"USD": "1333.50000000"})
        self.assertEqual(result["source_totals"], result["added_totals"])
        self.assertEqual(result["added_rows"], 84)
        actual = summary(self.store)
        self.assertEqual(actual["rows"], 84)
        self.assertEqual(actual["totals"], result["source_totals"])
        self.assertEqual(actual["kind"], "synthetic")
        self.assertEqual(actual["usage_start"], "2026-01-05T00:00:00+00:00")
        self.assertIsNone(actual["complete_through"])
        manifest = load_manifest(self.store)
        self.assertEqual((self.store / manifest["imports"][0]["raw"]).read_bytes(), self.csv.read_bytes())
        with duckdb.connect() as connection:
            data = connection.read_parquet(str(self.store / result["parquet"]))
            self.assertIn("DECIMAL(28,8)", [str(kind) for kind in data.types])
            self.assertEqual(data.project("data_kind").distinct().fetchall(), [("synthetic",)])

    def test_same_file_renamed_or_gz_does_not_duplicate(self):
        self.ingest()
        manifest_before = (self.store / "manifest.json").read_bytes()
        renamed = self.input / "renamed.csv"
        renamed.write_bytes(self.csv.read_bytes())
        for file in (self.csv, renamed, Path(self.generated["csv_gz"])):
            with self.subTest(file=file.name):
                self.assertEqual(self.ingest(file)["status"], "already_imported")
                self.assertEqual(summary(self.store)["rows"], 84)
                self.assertEqual((self.store / "manifest.json").read_bytes(), manifest_before)

    def test_overlap_is_deduplicated_by_reference(self):
        self.ingest(self.write(self.rows[:2], "part1.csv"))
        result = self.ingest(self.write(self.rows[1:3], "part2.csv"))
        self.assertEqual(result["duplicate_rows"], 1)
        self.assertEqual(result["added_rows"], 1)
        self.assertEqual(result["source_totals"], {"USD": "20.75000000"})
        self.assertEqual(result["added_totals"], {"USD": "10.50000000"})
        self.assertEqual(result["duplicate_totals"], {"USD": "10.25000000"})
        self.assertEqual(summary(self.store)["totals"], {"USD": "30.75000000"})
        self.assertEqual(summary(self.store)["rows"], 3)

    def test_reformatted_decimal_reference_is_still_duplicate(self):
        self.ingest(self.write(self.rows[:1]))
        self.rows[0]["cost/myCost"] = "10.0"
        result = self.ingest(self.write(self.rows[:1], "reformatted.csv"))
        self.assertEqual(result["added_rows"], 0)
        self.assertEqual(result["duplicate_rows"], 1)
        self.assertEqual(summary(self.store)["rows"], 1)

    def test_conflicting_reference_preserves_previous_store(self):
        self.ingest()
        before = (self.store / "manifest.json").read_bytes()
        self.rows[0]["cost/myCost"] = "999.00"
        with self.assertRaisesRegex(DataError, "conteúdo diferente"):
            self.ingest(self.write(self.rows))
        self.assertEqual((self.store / "manifest.json").read_bytes(), before)
        self.assertEqual(summary(self.store)["totals"], {"USD": "1333.50000000"})

    def test_two_currencies_are_never_added_and_negative_is_preserved(self):
        rows = self.rows[:3]
        rows[0]["cost/myCost"] = "0.10000001"
        rows[1]["cost/myCost"] = "-0.00000001"
        rows[2]["cost/currencyCode"] = "BRL"
        rows[2]["cost/myCost"] = "5.25"
        self.ingest(self.write(rows))
        self.assertEqual(summary(self.store)["totals"], {"BRL": "5.25000000", "USD": "0.10000000"})

    def test_invalid_costs_are_rejected_without_publication(self):
        for value in ("", "NaN", "Infinity", "1,23", "1e3", "1.123456789", "100000000000000000000"):
            with self.subTest(value=value):
                self.rows[0]["cost/myCost"] = value
                with self.assertRaises(DataError):
                    self.ingest(self.write(self.rows[:1]))
                self.assertIsNone(load_manifest(self.store))

    def test_correction_whole_batch_rejected_without_partial_commit(self):
        for flag, back in (("true", "prior"), ("false", "prior"), ("", "")):
            with self.subTest(flag=flag, back=back):
                self.rows[1]["lineItem/isCorrection"] = flag
                self.rows[1]["lineItem/backReferenceNo"] = back
                with self.assertRaisesRegex(DataError, "Correção"):
                    self.ingest(self.write(self.rows[:2]))
                self.assertIsNone(load_manifest(self.store))

    def test_invalid_periods_rejected(self):
        for start, end in (("2026-01-05", "2026-01-06"),
                           ("2026-01-05T01:00:00Z", "2026-01-05T00:00:00Z"),
                           ("invalid", "2026-01-06T00:00:00Z")):
            with self.subTest(start=start):
                self.rows[0]["lineItem/intervalUsageStart"] = start
                self.rows[0]["lineItem/intervalUsageEnd"] = end
                with self.assertRaises(DataError):
                    self.ingest(self.write(self.rows[:1]))

    def test_focus_is_identified_and_refused(self):
        focus = self.input / "focus.csv"
        focus.write_text("BilledCost,BillingCurrency,ChargePeriodStart\n1,USD,2026-01-05\n", encoding="utf-8")
        self.assertEqual(inspect_file(focus)["detected_format"], "focus")
        with self.assertRaisesRegex(DataError, "focus"):
            self.ingest(focus)

    def test_headers_missing_duplicate_and_empty_are_rejected(self):
        for content in ("", "a,a\n1,2\n", "cost/myCost\n1\n"):
            with self.subTest(content=content):
                file = self.input / "invalid.csv"
                file.write_text(content, encoding="utf-8")
                with self.assertRaises(DataError):
                    self.ingest(file)

    def test_duplicate_reference_inside_file_is_rejected(self):
        with self.assertRaisesRegex(DataError, "repetida"):
            self.ingest(self.write([self.rows[0], self.rows[0]]))

    def test_unknown_region_is_null_not_zero(self):
        self.rows[0]["product/region"] = ""
        result = self.ingest(self.write(self.rows[:1]))
        with duckdb.connect() as connection:
            self.assertEqual(connection.read_parquet(str(self.store / result["parquet"]))
                             .project("region").fetchall(), [(None,)])

    def test_empty_input_and_missing_store_are_not_zero(self):
        self.assertEqual(summary(self.store), {"status": "no_data", "rows": None, "totals": None})
        with self.assertRaisesRegex(DataError, "sem registros"):
            self.ingest(self.write([]))

    def test_source_kind_and_tenancy_cannot_mix(self):
        self.ingest()
        with self.assertRaisesRegex(DataError, "outra origem"):
            self.ingest(source_id="different")
        with self.assertRaisesRegex(DataError, "Tipo declarado"):
            self.ingest(kind="observed")
        self.rows[0]["lineItem/TenantId"] = "another-tenant"
        with self.assertRaisesRegex(DataError, "outra origem"):
            self.ingest(self.write(self.rows[:1]))

    def test_observed_source_requires_explicit_kind_but_no_demo_marker(self):
        rows = [{k: v for k, v in row.items() if not k.startswith("x_cloudscope/")} for row in self.rows[:1]]
        file = self.write(rows, headers=[key for key in HEADERS if not key.startswith("x_cloudscope/")])
        result = self.ingest(file, kind="partial", source_id="test-real-format")
        self.assertEqual(result["added_rows"], 1)
        self.assertEqual(summary(self.store)["kind"], "partial")
        self.assertIsNone(summary(self.store)["complete_through"])

    def test_lock_blocks_concurrent_writer(self):
        with writer_lock(self.store):
            with self.assertRaisesRegex(DataError, "Outra importação"):
                self.ingest()
        self.assertFalse((self.store / ".write.lock").exists())

    def test_failed_manifest_publish_keeps_previous_snapshot(self):
        self.ingest(self.write(self.rows[:1], "first.csv"))
        before = (self.store / "manifest.json").read_bytes()
        original = os.replace

        def fail_manifest(src, dst):
            if Path(dst).name == "manifest.json":
                raise OSError("falha simulada de publicação")
            return original(src, dst)

        with patch("cloudscope.ingest.os.replace", side_effect=fail_manifest):
            with self.assertRaisesRegex(OSError, "simulada"):
                self.ingest(self.write(self.rows[1:2], "second.csv"))
        self.assertEqual((self.store / "manifest.json").read_bytes(), before)
        self.assertEqual(summary(self.store)["rows"], 1)
        self.assertFalse((self.store / ".write.lock").exists())
        # O arquivo órfão é ignorado; o retry publica apenas uma vez.
        self.assertEqual(self.ingest(self.input / "second.csv")["added_rows"], 1)
        self.assertEqual(summary(self.store)["rows"], 2)

    def test_missing_active_parquet_is_error_not_zero(self):
        result = self.ingest()
        (self.store / result["parquet"]).unlink()
        with self.assertRaisesRegex(DataError, "ausente"):
            summary(self.store)

    def test_cli_invalid_input_returns_error_without_traceback(self):
        invalid = self.input / "invalid.csv"
        invalid.write_text("BilledCost,BillingCurrency,ChargePeriodStart\n1,USD,x\n", encoding="utf-8")
        cli = Path(__file__).resolve().parents[1] / "cloudscope_cli.py"
        completed = subprocess.run([sys.executable, str(cli), "import", str(invalid),
                                    "--store", str(self.store), "--source-id", "test",
                                    "--kind", "observed"], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("Erro:", completed.stderr)
        self.assertNotIn("Traceback", completed.stderr)


if __name__ == "__main__":
    unittest.main()
