import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from cloudscope.api import create_app
from cloudscope.finance import finance_dashboard, import_finance, validate_capture, record_failure
from cloudscope.projections import demo_scenarios
from cloudscope.finance_demo import ACCOUNT, demo_capture, generate_finance_demo
from cloudscope.finance_scenario import export_scenario
from cloudscope.formats import DataError


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='cloudscope-finance-test-'); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.workspace = self.root / 'store'; self.store = self.root / 'finance'

    def capture(self, change=None):
        meta, raw = demo_capture(); rows = json.loads(raw)
        if change: change(meta, rows)
        raw = json.dumps(rows).encode(); meta['sha256'] = hashlib.sha256(raw).hexdigest()
        folder = self.root / 'capture'; folder.mkdir(exist_ok=True)
        (folder / 'capture.json').write_text(json.dumps(meta), encoding='utf-8'); (folder / 'records.json').write_bytes(raw)
        return folder

    def test_exact_catalog_currencies_non_additive_parent_and_null(self):
        generate_finance_demo(self.workspace)
        view = finance_dashboard(self.store)
        self.assertEqual(view['summary'], dict(observed=6, subscriptions=3, services=3, lines_with_reported_balance=2))
        row = next(r for r in view['records'] if r['service_id'] == 'demo-line-a')
        self.assertEqual(row['available_amount'], '120.123456789123456789')
        self.assertEqual(finance_dashboard(self.store, currency='BRL')['summary']['observed'], 2)
        self.assertIsNone(next(r for r in view['records'] if r['record_id'] == 'subscription:demo-sub-a')['available_amount'])
        self.assertFalse(view['metadata']['legal_document_verified'])

    def test_incomplete_retains_previous_and_empty_is_not_failure(self):
        import_finance(self.capture(), self.store, ACCOUNT); before = (self.store / 'manifest.json').read_bytes()
        result = import_finance(self.capture(lambda m,r:m.update(capture_complete=False)), self.store, ACCOUNT)
        self.assertFalse(result['published']); self.assertEqual((self.store / 'manifest.json').read_bytes(), before)
        self.assertEqual(finance_dashboard(self.store)['last_attempt']['status'], 'failed')
        self.assertIsNone(finance_dashboard(self.root / 'missing')['pagination']['total'])
        def empty(meta, rows):
            rows.clear(); meta['rows']=0
            meta['operations']=[{'operation':'ListOrganizationSubscriptions','region':'sa-saopaulo-1','status':'passed','returned':0}]
        import_finance(self.capture(empty),self.root/'empty-finance',ACCOUNT)
        view=finance_dashboard(self.root/'empty-finance')
        self.assertEqual(view['status'],'empty_catalog');self.assertEqual(view['summary']['observed'],0)
        self.assertEqual(view['records'],[])

    def test_wrong_account_currency_float_secret_and_duplicate_rejected(self):
        changes = [lambda m,r:r[1].update(currency='BRL'), lambda m,r:r[1].update(available_amount=1.2),
                   lambda m,r:r[1].update(wallet='SECRET'), lambda m,r:r[1].update(available_amount='0.0000000000000000001'),
                   lambda m,r:r[1].update(record_id=r[0]['record_id']), lambda m,r:r[1].update(currency=None)]
        for change in changes:
            with self.assertRaises(DataError): validate_capture(self.capture(change), ACCOUNT)
        with self.assertRaises(DataError): validate_capture(self.capture(), '0'*64)
        def drop_line(meta,rows):
            rows.pop(1);meta['rows']=len(rows)
        with self.assertRaisesRegex(DataError,'Contagem de linhas'):validate_capture(self.capture(drop_line),ACCOUNT)

    def test_synthetic_projection_is_independent_from_observed_catalog(self):
        args={'scenario_id':'demo-usd','snapshot_version':demo_scenarios()['version'],'daily_spend':'3','horizon_days':3}
        with TestClient(create_app(self.workspace,self.root/'no-ui')) as client:
            before=client.get('/api/finance/project',params=args).json()
            def observed(meta,rows):
                meta['data_kind']='partial';rows[1]['available_amount']='999.00'
            import_finance(self.capture(observed),self.store,ACCOUNT)
            catalog=client.get('/api/finance').json()
            self.assertEqual(catalog['metadata']['kind'],'partial')
            self.assertEqual(next(r for r in catalog['records'] if r['service_id']=='demo-line-a')['available_amount'],'999.000000000000000000')
            self.assertEqual(client.get('/api/finance/project',params=args).json(),before)
            self.assertEqual(before['summary']['closing_balance'],'111.123456789123456789')
            self.assertFalse(before['source']['observed_balance_used'])
            self.assertEqual(client.get('/api/finance/project',params=args|{'snapshot_version':'0'*64}).status_code,422)

    def test_import_idempotence_and_old_parquet_immutable(self):
        folder = self.capture(); import_finance(folder, self.store, ACCOUNT)
        manifest = json.loads((self.store / 'manifest.json').read_text()); path = self.store / manifest['current']['parquet']; before = path.read_bytes()
        self.assertEqual(import_finance(folder, self.store, ACCOUNT)['status'], 'already_imported')
        self.assertEqual(path.read_bytes(), before)

    def test_collector_auth_failure_preserves_catalog_and_records_unknown_region(self):
        generate_finance_demo(self.workspace); before=(self.store/'manifest.json').read_bytes()
        record_failure(self.workspace,{'status':'failed','http_status':401,'code':'NotAuthenticated','detail':'SECRET_MUST_NOT_APPEAR'})
        view=finance_dashboard(self.store)
        self.assertEqual((self.store/'manifest.json').read_bytes(),before)
        self.assertEqual(view['last_attempt']['status'],'failed')
        self.assertEqual(view['last_attempt']['operations'][0]['region'],'unknown')
        self.assertNotIn('SECRET_MUST_NOT_APPEAR',json.dumps(view))

    def test_manual_scenario_cannot_modify_observed_catalog_or_overwrite_manifest(self):
        generate_finance_demo(self.workspace); before = (self.store / 'manifest.json').read_bytes()
        spec = dict(currency='USD',reference_date='2026-01-12',opening_balance='10',expires_on=None,daily_spend='1',horizon_days=2,contributions=[])
        source = self.root / 'scenario.json'; source.write_text(json.dumps({'version':1,'account_hash':ACCOUNT,'source_reference':'Premissas fictícias','scenario_kind':'synthetic','scenario':spec}))
        output = self.root / 'projection.json'; export_scenario(self.workspace,source,output)
        self.assertEqual(json.loads(output.read_text())['source']['kind'], 'synthetic_local_assumptions')
        self.assertEqual((self.store / 'manifest.json').read_bytes(), before)
        with self.assertRaises(DataError): export_scenario(self.workspace,source,self.store/'manifest.json')

    def test_api_reads_only_rejects_bad_filters_and_scenario(self):
        generate_finance_demo(self.workspace)
        with TestClient(create_app(self.workspace,self.root/'no-ui')) as client:
            response=client.get('/api/finance'); self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers['cache-control'],'no-store'); self.assertEqual(client.post('/api/finance').status_code,405)
            self.assertEqual(client.get('/api/finance?currency=usd').status_code,422)
            args={'scenario_id':'demo-usd','snapshot_version':response.json()['scenarios']['version'],'daily_spend':'3','horizon_days':3}
            self.assertEqual(client.get('/api/finance/project',params=args).json()['kind'],'projected')
            self.assertEqual(client.get('/api/finance/project',params=args).json()['source']['observed_balance_used'],False)
            self.assertEqual(client.get('/api/finance/project',params=args|{'scenario_id':'service:real-line'}).status_code,422)
            self.assertEqual(client.get('/api/finance/project',params=args|{'contributions':'{}'}).status_code,422)
