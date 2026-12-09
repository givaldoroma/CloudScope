import base64
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from csv_download import MAX_COMPRESSED, download_reports
from tests.test_reader import RawBody


class CsvDownloadTests(unittest.TestCase):
    def reader(self, wrong_md5=False, oversized=False):
        raw = gzip.compress(b'lineItem/referenceNo,cost/myCost\nficticio,1.123456789012\n')
        md5 = base64.b64encode(hashlib.md5(raw).digest()).decode()
        objects = [SimpleNamespace(name=f"reports/cost-csv/PRIVATE_{i}.csv.gz", size=len(raw),
                                  time_created=f"2026-01-0{i}", md5=md5) for i in (1, 2)]
        if wrong_md5:
            objects[-1].md5 = "wrong"
        if oversized:
            objects[-1].size = MAX_COMPRESSED + 1
        self.calls, self.bodies = [], []

        def get(*args, **kwargs):
            self.calls.append(args[2])
            body = RawBody(raw)
            self.bodies.append(body)
            return SimpleNamespace(data=body)

        storage = SimpleNamespace(list_objects=lambda *a, **k: SimpleNamespace(
            data=SimpleNamespace(objects=objects, next_start_with=None)), get_object=get)
        return SimpleNamespace(home_region="sa-saopaulo-1", tenancy="PRIVATE_TENANCY", account_hash="ficticio",
            oci=SimpleNamespace(object_storage=SimpleNamespace(ObjectStorageClient=object), __version__="ficticio"),
            client=lambda *args: storage)

    def test_latest_complete_file_has_hashes_and_private_names_stay_out_of_console(self):
        reader = self.reader()
        with tempfile.TemporaryDirectory() as directory:
            result = download_reports(reader, Path(directory), 1)
            capture = json.loads(Path(result["capture"]).read_text())
            self.assertEqual(capture["files"][0]["object_name"], "reports/cost-csv/PRIVATE_2.csv.gz")
            self.assertEqual(len(capture["files"]), 1)
            self.assertNotIn("PRIVATE_", json.dumps(result))
            self.assertFalse(capture["complete_tenancy"])
        self.assertTrue(self.bodies[0].closed)

    def test_bad_md5_does_not_publish_capture_descriptor(self):
        reader = self.reader(wrong_md5=True)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "MD5"):
                download_reports(reader, Path(directory), 1)
            self.assertEqual(list(Path(directory).rglob('capture.local.json')), [])
        self.assertTrue(self.bodies[0].closed)

    def test_oversized_file_is_rejected_before_download(self):
        reader = self.reader(oversized=True)
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "8 MiB"):
            download_reports(reader, Path(directory), 1)
        self.assertEqual(self.calls, [])
