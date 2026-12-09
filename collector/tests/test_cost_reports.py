import gzip
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from cost_reports import HEADER_BYTES, ROOT, SAMPLE_BYTES, console_result, inspect_header, test_cost_reports
from tests.test_reader import RawBody


class ReportAccessTests(unittest.TestCase):
    def reader(self, objects=None, error=None, raw=None, download_error=None):
        self.calls = []
        self.body = RawBody(raw if raw is not None else gzip.compress(b'lineItem/referenceNo,cost/myCost\nficticio,1.2\n'))

        def listing(*args, **kwargs):
            self.calls.append(("ListObjects", args, kwargs))
            if error:
                raise error
            return SimpleNamespace(data=SimpleNamespace(objects=objects if objects is not None else [
                SimpleNamespace(name="reports/cost-csv/PRIVATE_FILENAME.csv.gz", size=len(self.body.raw))]))

        def download(*args, **kwargs):
            self.calls.append(("GetObject", args, kwargs))
            if download_error:
                raise download_error
            return SimpleNamespace(data=self.body)

        return SimpleNamespace(home_region="sa-saopaulo-1", account_hash="ficticio",
            tenancy="PRIVATE_TENANCY", oci=SimpleNamespace(object_storage=SimpleNamespace(ObjectStorageClient=object)),
            client=lambda *args: SimpleNamespace(list_objects=listing, get_object=download))

    def test_list_and_download_prove_access_without_exposing_real_identifiers(self):
        reader = self.reader()
        with tempfile.TemporaryDirectory() as directory:
            report = test_cost_reports(reader, Path(directory))
            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["header"]["detected_format"], "oci-proprietary")
            self.assertTrue(Path(report["report"]).is_file())
            self.assertTrue((Path(report["report"]).parent / "sample.csv.gz.part").is_file())
        output = json.dumps(console_result(report))
        self.assertNotIn("PRIVATE_FILENAME", output)
        self.assertNotIn("PRIVATE_TENANCY", output)
        self.assertFalse(report["imported"])
        self.assertTrue(self.body.closed)
        self.assertEqual(self.calls[1][2]["range"], f"bytes=0-{SAMPLE_BYTES - 1}")

    def test_404_is_not_presented_as_empty_or_success(self):
        error = Exception("PRIVATE_TOKEN_VALUE")
        error.status, error.code = 404, "BucketNotFound"
        reader = self.reader(error=error)
        with tempfile.TemporaryDirectory() as directory:
            report = test_cost_reports(reader, Path(directory))
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["operations"][0]["http_status"], 404)
            self.assertEqual(len(self.calls), 1)
            self.assertNotIn("PRIVATE_TOKEN_VALUE", Path(report["report"]).read_text())

    def test_empty_listing_and_download_denial_cannot_pass(self):
        for objects, error, expected in [([], None, "empty"), (None, PermissionError("PRIVATE"), "failed")]:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as directory:
                reader = self.reader(objects=objects, download_error=error)
                report = test_cost_reports(reader, Path(directory))
                self.assertEqual(report["status"], expected)

    def test_download_is_bounded_even_if_service_ignores_range(self):
        reader = self.reader(raw=b"a" * (SAMPLE_BYTES * 3))
        with tempfile.TemporaryDirectory() as directory:
            report = test_cost_reports(reader, Path(directory))
            sample = Path(report["report"]).parent / "sample.csv.gz.part"
            self.assertEqual(sample.stat().st_size, SAMPLE_BYTES)
        self.assertTrue(self.body.closed)
        self.assertEqual(report["header"]["status"], "incomplete")

    def test_compressed_header_cannot_expand_without_limit(self):
        result = inspect_header(gzip.compress(b"a" * (HEADER_BYTES * 4) + b"\n"))
        self.assertEqual(result["status"], "incomplete")

    def test_public_output_is_rejected_before_cloud_calls(self):
        reader = self.reader()
        with self.assertRaisesRegex(ValueError, "arquivos públicos"):
            test_cost_reports(reader, ROOT / "frontend/public/PRIVATE")
        self.assertEqual(self.calls, [])
