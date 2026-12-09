import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cloudscope.api import create_app
from cloudscope.formats import DataError
from cloudscope.inventory import import_inventory, inventory_dashboard
from cloudscope.inventory_demo import generate_inventory_demo


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cloudscope-inventory-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = self.root / "inventory"
        self.capture = self.root / "capture"
        self.capture.mkdir()
        import cloudscope.inventory_demo as demo
        real_import = import_inventory

        def capture_only(folder, store):
            self.raw = (folder / "resources.json").read_bytes()
            self.meta = json.loads((folder / "capture.json").read_text())
            return {"status": "prepared"}

        with patch.object(demo, "import_inventory", side_effect=capture_only):
            generate_inventory_demo(self.root / "unused")
        self.real_import = real_import

    def write(self, rows=None, **changes):
        meta = {**self.meta, **changes}
        raw = self.raw if rows is None else json.dumps(rows).encode()
        meta.update(rows=len(json.loads(raw)), sha256=hashlib.sha256(raw).hexdigest())
        (self.capture / "resources.json").write_bytes(raw)
        (self.capture / "capture.json").write_text(json.dumps(meta), encoding="utf-8")
        return self.capture

    def test_demo_counts_types_precision_and_account_binding(self):
        result = import_inventory(self.write(), self.store)
        self.assertEqual(result['rows'], 8)
        view = inventory_dashboard(self.store)
        self.assertEqual(view['summary'], {'observed': 8, 'verified': 8, 'instances': 3, 'volumes': 5})
        self.assertEqual(view['metadata']['kind'], 'synthetic')
        self.assertFalse(view['metadata']['complete_tenancy'])
        self.assertEqual(next(row for row in view['records'] if row['resource_type'] == 'Instance')['ocpus'], '2')
        with self.assertRaisesRegex(DataError, 'contas diferentes'):
            inventory_dashboard(self.store, expected_account_hash='0' * 64)

    def test_repeated_capture_does_not_duplicate_or_rewrite_snapshot(self):
        import_inventory(self.write(), self.store)
        before = (self.store / 'manifest.json').read_bytes()
        self.assertEqual(import_inventory(self.capture, self.store)['status'], 'already_imported')
        self.assertEqual((self.store / 'manifest.json').read_bytes(), before)
        self.assertEqual(inventory_dashboard(self.store)['summary']['observed'], 8)

    def test_new_snapshot_replaces_not_adds_and_keeps_old_parquet(self):
        import_inventory(self.write(), self.store)
        previous = json.loads((self.store / 'manifest.json').read_text())['current']['parquet']
        before = (self.store / previous).read_bytes()
        rows = json.loads(self.raw)
        rows[0]['state'] = 'STOPPED'
        import_inventory(self.write(rows, collected_at='2026-01-13T00:00:00Z'), self.store)
        self.assertEqual((self.store / previous).read_bytes(), before)
        self.assertEqual(inventory_dashboard(self.store)['summary']['observed'], 8)
        self.assertEqual(len(json.loads((self.store / 'manifest.json').read_text())['snapshots']), 2)

    def test_failed_search_preserves_previous_and_is_visible(self):
        import_inventory(self.write(), self.store)
        before = (self.store / 'manifest.json').read_bytes()
        ops = [{'operation': 'SearchResources', 'region': region, 'status': 'failed', 'code': 'NotAuthorizedOrNotFound', 'http_status': 404} for region in self.meta['selected_regions']]
        result = import_inventory(self.write([], collected_at='2026-01-13T00:00:00Z', search_complete=False, operations=ops), self.store)
        self.assertFalse(result['published'])
        self.assertEqual((self.store / 'manifest.json').read_bytes(), before)
        view = inventory_dashboard(self.store)
        self.assertEqual(view['summary']['observed'], 8)
        self.assertEqual(view['last_attempt']['status'], 'failed')

    def test_no_capture_and_failed_first_attempt_are_not_zero_resources(self):
        self.assertIsNone(inventory_dashboard(self.store)['summary'])
        ops = [{'operation': 'SearchResources', 'region': region, 'status': 'failed'} for region in self.meta['selected_regions']]
        import_inventory(self.write([], search_complete=False, operations=ops), self.store)
        self.assertEqual(inventory_dashboard(self.store)['status'], 'failed')
        self.assertIsNone(inventory_dashboard(self.store)['pagination']['total'])

    def test_get_failure_keeps_index_record_without_capacity_or_false_confirmation(self):
        rows = json.loads(self.raw)
        rows[0].update(detail_status='failed', source='OCI_RESOURCE_SEARCH', shape=None, ocpus=None, memory_gbs=None)
        ops = json.loads(json.dumps(self.meta['operations']))
        for op in ops:
            if op.get('resource_id') == rows[0]['resource_id']:
                op.update(status='failed', http_status=403, code='NotAuthorized')
        import_inventory(self.write(rows, operations=ops), self.store)
        view = inventory_dashboard(self.store)
        self.assertEqual(view['summary']['observed'], 8)
        self.assertEqual(view['summary']['verified'], 7)
        self.assertEqual(view['metadata']['detail_failures'], 1)
        rows[0]['ocpus'] = '2'
        with self.assertRaisesRegex(DataError, 'Capacidade não confirmada'):
            import_inventory(self.write(rows, operations=ops), self.store)

    def test_tampered_hash_extra_fields_and_duplicate_ids_are_rejected(self):
        self.write()
        (self.capture / 'resources.json').write_bytes(b'[]')
        with self.assertRaisesRegex(DataError, 'alterada'):
            import_inventory(self.capture, self.store)
        rows = json.loads(self.raw)
        rows[0]['user_data'] = 'FAKE_PRIVATE_DATA'
        with self.assertRaisesRegex(DataError, 'Campos inesperados'):
            import_inventory(self.write(rows), self.store)
        rows = json.loads(self.raw)
        rows.append(rows[0])
        with self.assertRaisesRegex(DataError, 'repetido'):
            import_inventory(self.write(rows), self.store)
        self.assertFalse((self.store / 'manifest.json').exists())

    def test_wrong_account_stale_capture_and_missing_get_proof_are_rejected(self):
        with self.assertRaisesRegex(DataError, 'outra conta'):
            import_inventory(self.write(), self.store, expected_account_hash='0' * 64)
        with self.assertRaisesRegex(DataError, 'detalhe não comprovada'):
            import_inventory(self.write(operations=self.meta['operations'][:2]), self.store)
        ops = json.loads(json.dumps(self.meta['operations']))
        ops[0]['returned'] = 999
        with self.assertRaisesRegex(DataError, 'Contagem da busca'):
            import_inventory(self.write(operations=ops), self.store)
        import_inventory(self.write(), self.store)
        with self.assertRaisesRegex(DataError, 'anterior'):
            import_inventory(self.write(collected_at='2026-01-11T00:00:00Z'), self.store)

    def test_api_filters_pagination_literal_search_and_no_credentials(self):
        import_inventory(self.write(), self.store)
        client = TestClient(create_app(self.root / 'costs', self.root / 'no-frontend'))
        result = client.get('/api/inventory', params={'resource_type': 'Instance', 'region': 'sa-saopaulo-1'}).json()
        self.assertEqual(result['summary']['observed'], 2)
        self.assertEqual(result['summary']['volumes'], 0)
        self.assertEqual(client.get('/api/inventory', params={'state': 'STOPPED'}).json()['summary']['observed'], 1)
        self.assertEqual(client.get('/api/inventory', params={'q': "' OR 1=1 --"}).json()['summary']['observed'], 0)
        ids = []
        for page in range(1, 5):
            body = client.get('/api/inventory', params={'page': page, 'page_size': 2}).json()
            ids.extend(row['resource_id'] for row in body['records'])
        self.assertEqual(len(set(ids)), 8)
        self.assertEqual(client.get('/api/inventory', params={'page': 0}).status_code, 422)
        self.assertEqual(client.get('/api/inventory', params={'resource_type': 'Database'}).status_code, 422)
        self.assertEqual(client.post('/api/inventory').status_code, 405)
        self.assertEqual(client.get('/api/inventory').headers['cache-control'], 'no-store')
        self.assertNotIn('resource_id', client.get('/api/inventory').json()['metadata']['operations'][0])

    def test_failed_manifest_publish_does_not_replace_previous(self):
        import_inventory(self.write(), self.store)
        before = (self.store / 'manifest.json').read_bytes()
        original = __import__('os').replace
        def fail(source, target):
            if Path(target).name == 'manifest.json':
                raise OSError('falha simulada')
            return original(source, target)
        with patch('cloudscope.inventory.os.replace', side_effect=fail), self.assertRaises(OSError):
            import_inventory(self.write(collected_at='2026-01-13T00:00:00Z'), self.store)
        self.assertEqual((self.store / 'manifest.json').read_bytes(), before)
        self.assertEqual(inventory_dashboard(self.store)['last_attempt']['status'], 'pending')

    def test_successful_empty_index_is_distinct_from_failure_and_no_capture(self):
        ops = [{'operation': 'SearchResources', 'region': region, 'status': 'passed', 'returned': 0} for region in self.meta['selected_regions']]
        import_inventory(self.write([], operations=ops), self.store)
        view = inventory_dashboard(self.store)
        self.assertEqual(view['status'], 'empty_index')
        self.assertEqual(view['summary']['observed'], 0)
        self.assertEqual(view['last_attempt']['status'], 'passed')
        self.assertFalse(view['metadata']['complete_tenancy'])
