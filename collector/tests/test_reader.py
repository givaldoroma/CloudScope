import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from oci_reader import GROUPS, OCIReader, safe_error


class RawBody:
    def __init__(self, raw):
        self.raw = raw
        self.closed = False

    def iter_content(self, chunk_size):
        yield self.raw

    def close(self):
        self.closed = True


class SDKReaderTests(unittest.TestCase):
    def reader(self, pages):
        reader = OCIReader.__new__(OCIReader)
        reader.tenancy = "ficticio"
        reader.home_region = "sa-saopaulo-1"
        reader.operations = []
        reader.oci = SimpleNamespace(usage_api=SimpleNamespace(UsageapiClient=object,
            models=SimpleNamespace(RequestSummarizedUsagesDetails=lambda **kwargs: kwargs)))
        self.calls = []

        def call(path, method, **kwargs):
            self.calls.append((path, method, kwargs))
            return pages.pop(0)

        reader.client = lambda *args: SimpleNamespace(base_client=SimpleNamespace(call_api=call))
        return reader

    def test_raw_decimal_bytes_preserved_and_only_cost_query_called(self):
        raw = b'{"groupBy":["service","region","compartmentId"],"items":[{"computedAmount":0.123456789012345678}]}'
        body = RawBody(raw)
        reader = self.reader([SimpleNamespace(data=body, headers={})])
        with tempfile.TemporaryDirectory() as directory:
            result = reader.query_costs(date(2026, 1, 5), Path(directory))
            self.assertEqual((Path(directory) / result["pages"][0]["file"]).read_bytes(), raw)
        self.assertTrue(body.closed)
        path, method, params = self.calls[0]
        self.assertEqual((path, method), ("/usage", "POST"))
        self.assertEqual(params["body"]["query_type"], "COST")
        self.assertEqual(params["body"]["group_by"], GROUPS)
        self.assertEqual(params["response_type"], "stream")

    def test_pagination_and_repeated_token_guard(self):
        raw = b'{"groupBy":[],"items":[]}'
        pages = [SimpleNamespace(data=RawBody(raw), headers={"opc-next-page": "ficticio"}),
                 SimpleNamespace(data=RawBody(raw), headers={"opc-next-page": "ficticio"})]
        reader = self.reader(pages)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "repetido"):
                reader.query_costs(date(2026, 1, 5), Path(directory))
        self.assertEqual(self.calls[1][2]["query_params"]["page"], "ficticio")

    def test_unknown_group_cannot_trigger_arbitrary_query(self):
        reader = self.reader([])
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "não autorizado"):
                reader.query_costs(date(2026, 1, 5), Path(directory), ["resourceId"])
        self.assertEqual(self.calls, [])

    def test_error_output_does_not_include_credentials_or_raw_message(self):
        error = Exception("FAKE_PRIVATE_KEY and FAKE_TOKEN_VALUE")
        result = safe_error(error)
        self.assertNotIn("FAKE_PRIVATE_KEY", json.dumps(result))
        self.assertNotIn("FAKE_TOKEN_VALUE", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
