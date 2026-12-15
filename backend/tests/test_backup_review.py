import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloudscope.backup_demo import generate_backup_demo
from cloudscope.backup_review import create_review, export_review, load_snapshot, ROOT
from cloudscope.backups import backup_dashboard
from cloudscope.formats import DataError


class BackupReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='cloudscope-review-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspace = self.root / 'store'
        generate_backup_demo(self.workspace)
        self.now = '2026-01-13T02:00:00Z'

    def test_review_separates_facts_without_certifying_protection(self):
        review = create_review(self.workspace, generated_at=self.now)
        self.assertEqual(review['summary']['direct_databases'], 4)
        self.assertEqual(review['summary']['unconfirmed_pdb_parents'], 1)
        disabled = next(row for row in review['records'] if row['resource_id'] == 'demo-db-off')
        self.assertEqual({item['code'] for item in disabled['findings']}, {'AUTOMATIC_BACKUP_DISABLED', 'HISTORY_EMPTY'})
        self.assertEqual(disabled['lifecycle_group'], 'available')
        self.assertEqual(review['assessment']['compliance'], 'not_evaluated')
        self.assertIsNone(review['assessment']['rpo_target'])
        self.assertFalse(review['assessment']['restore_tested'])
        self.assertEqual(review['source']['age_seconds'], 86400)

    def test_autonomous_unknown_is_not_disabled_and_pdb_does_not_duplicate(self):
        review = create_review(self.workspace, generated_at=self.now)
        adb = next(row for row in review['records'] if row['resource_id'] == 'demo-adb-auto')
        child = next(row for row in review['records'] if row['resource_id'] == 'demo-pdb-a')
        self.assertIsNone(adb['auto_backup_enabled'])
        self.assertEqual(adb['findings'], [])
        self.assertEqual(child['findings'], [])
        self.assertIsNone(child['history_count'])
        self.assertEqual(review['summary']['by_lifecycle']['available']['finding_counts']['LATEST_RECORD_FAILED'], 1)

    def test_terminated_and_historical_failures_are_separate_from_available(self):
        view = backup_dashboard(self.root / 'backups', page_size=100)
        row = next(row for row in view['records'] if row['resource_id'] == 'demo-db-a')
        row['inventory_state'] = 'TERMINATED'
        with patch('cloudscope.backup_review.backup_dashboard', return_value=view):
            review = create_review(self.workspace, generated_at=self.now)
        groups = review['summary']['by_lifecycle']
        self.assertEqual(groups['terminated_or_terminating']['finding_counts']['LATEST_RECORD_FAILED'], 1)
        self.assertNotIn('LATEST_RECORD_FAILED', groups['available']['finding_counts'])

    def test_no_snapshot_is_unknown_while_valid_empty_snapshot_is_zero_targets(self):
        unknown = create_review(self.root / 'empty' / 'store', generated_at=self.now)
        self.assertIsNone(unknown['summary']['direct_databases'])
        self.assertIsNone(unknown['summary']['by_lifecycle'])
        self.assertIsNone(unknown['source']['age_seconds'])
        self.assertEqual(unknown['data_status'], 'no_data')
        view = backup_dashboard(self.root / 'backups', region='eu-frankfurt-1', page_size=100)
        with patch('cloudscope.backup_review.backup_dashboard', return_value=view):
            empty = create_review(self.workspace, generated_at=self.now)
        self.assertEqual(empty['summary']['direct_databases'], 0)

    def test_collects_all_pages_and_rejects_version_change(self):
        first = {'metadata': {'version': 'snapshot-a'}, 'pagination': {'pages': 2, 'total': 2},
                 'records': [{'region': 'demo-region', 'resource_id': 'demo-a'}]}
        second = copy.deepcopy(first)
        second['records'] = [{'region': 'demo-region', 'resource_id': 'demo-b'}]
        with patch('cloudscope.backup_review.backup_dashboard', side_effect=[first, second]):
            self.assertEqual(len(load_snapshot(self.root, None)[1]), 2)
        second['metadata']['version'] = 'snapshot-b'
        with patch('cloudscope.backup_review.backup_dashboard', side_effect=[first, second]):
            with self.assertRaisesRegex(DataError, 'mudou'):
                load_snapshot(self.root, None)

    def test_export_whitelist_private_path_and_existing_file_preserved(self):
        output = self.root / 'review.json'
        result = export_review(self.workspace, output, generated_at=self.now)
        self.assertFalse(result['cloud_queried'])
        report = json.loads(output.read_text(encoding='utf-8'))
        self.assertNotIn('backups_json', report['records'][0])
        view = backup_dashboard(self.root / 'backups', page_size=100)
        view['records'][0]['wallet'] = 'PRIVATE_VALUE_MUST_NOT_BE_EXPORTED'
        with patch('cloudscope.backup_review.backup_dashboard', return_value=view):
            self.assertNotIn('PRIVATE_VALUE_MUST_NOT_BE_EXPORTED', json.dumps(create_review(self.workspace)))
        before = output.read_bytes()
        with patch('cloudscope.backup_review.MAX_BYTES', 1), self.assertRaises(DataError):
            export_review(self.workspace, output, generated_at=self.now)
        self.assertEqual(output.read_bytes(), before)
        with self.assertRaises(DataError):
            export_review(self.workspace, ROOT / 'frontend/public/review.json', generated_at=self.now)
        output.write_text('{"report_type":"another-report"}', encoding='utf-8')
        with self.assertRaises(DataError):
            export_review(self.workspace, output, generated_at=self.now)
        self.assertEqual(output.read_text(encoding='utf-8'), '{"report_type":"another-report"}')
        manifest = self.root / 'backups/manifest.json'
        original = manifest.read_bytes()
        with self.assertRaises(DataError):
            export_review(self.workspace, manifest, generated_at=self.now)
        self.assertEqual(manifest.read_bytes(), original)
        with self.assertRaises(DataError):
            export_review(self.workspace, self.root / 'MANIFEST.JSON', generated_at=self.now)
        self.assertTrue(before)

    def test_dates_are_observation_dates_and_future_clock_is_explicit(self):
        review = create_review(self.workspace, generated_at='2026-01-01T00:00:00Z')
        self.assertTrue(review['source']['clock_review_required'])
        self.assertIsNone(review['source']['age_seconds'])
        self.assertTrue(all(row['observed_at'].startswith('2026-01-12') for row in review['records']))

    def test_region_without_snapshot_is_kept_as_a_coverage_gap(self):
        review = create_review(self.workspace, generated_at=self.now)
        gap = next(row for row in review['coverage_findings'] if row['region'] == 'us-phoenix-1')
        self.assertFalse(gap['snapshot_available'])
        self.assertEqual(gap['status'], 'not_queried')
        policy = next(row for row in review['records'] if row['resource_id'] == 'demo-db-policy')
        self.assertEqual([item['code'] for item in policy['findings']], ['POLICY_UNAVAILABLE'])
