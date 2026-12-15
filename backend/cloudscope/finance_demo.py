"""Catálogo e cenário reproduzíveis; nenhum dado de conta real é lido."""

import hashlib
import json
import tempfile
from pathlib import Path

from .finance import COLUMNS, import_finance
from .projections import demo_scenarios
from .regional import atomic_json

ACCOUNT = hashlib.sha256(b'demo-tenancy-ficticia').hexdigest()


def demo_capture():
    rows, operations = [], [{'operation': 'ListOrganizationSubscriptions', 'region': 'sa-saopaulo-1', 'status': 'passed', 'returned': 3}]
    for name, currency, balance in (('a', 'USD', '120.123456789123456789'), ('b', 'BRL', '250.00'), ('unknown', 'USD', None)):
        parent = {key: None for key in COLUMNS}
        parent.update(record_id='subscription:demo-sub-' + name, record_type='Subscription', subscription_id='demo-sub-' + name,
                      display_name='Assinatura fictícia ' + name, currency=currency, status='ACTIVE', time_start='2026-01-01T00:00:00Z',
                      time_end='2026-02-01T00:00:00Z', total_value='500.00', source='ListOrganizationSubscriptions', detail_status='index')
        line = dict(parent, record_id='service:demo-line-' + name, record_type='SubscribedService', service_id='demo-line-' + name,
                    available_amount=balance, used_amount='379.876543210876543211' if name == 'a' else '250.00' if name == 'b' else None, source='ListSubscriptions',
                    detail_status='summary', pricing_model='MODELO_FICTICIO')
        rows.extend([parent, line])
        operations.append({'operation': 'ListSubscriptions', 'resource_id': parent['subscription_id'], 'region': 'sa-saopaulo-1', 'status': 'passed', 'returned': 1})
    raw = json.dumps(rows, ensure_ascii=False).encode('utf-8')
    meta = {'version': 1, 'source_type': 'OCI_ONESUBSCRIPTION', 'data_kind': 'synthetic', 'account_hash': ACCOUNT,
            'collected_at': '2026-01-12T12:00:00Z', 'region': 'sa-saopaulo-1', 'capture_complete': True, 'rows': len(rows),
            'sha256': hashlib.sha256(raw).hexdigest(), 'operations': operations, 'cloud_modified': False,
            'legal_document_verified': False, 'complete_tenancy': False}
    return meta, raw


def generate_finance_demo(workspace):
    with tempfile.TemporaryDirectory(prefix='cloudscope-finance-demo-') as directory:
        folder = Path(directory)
        meta, raw = demo_capture()
        (folder / 'capture.json').write_text(json.dumps(meta), encoding='utf-8')
        (folder / 'records.json').write_bytes(raw)
        result = import_finance(folder, workspace.parent / 'finance', ACCOUNT)
    template = workspace.parent / 'finance/scenario-demo.input.json'
    if not template.exists():
        initial = demo_scenarios()['records'][0]
        spec = {key: initial[key] for key in ('currency', 'reference_date', 'opening_balance', 'expires_on')}
        spec.update(daily_spend='3', horizon_days=30, contributions=[])
        atomic_json(template, {'version': 1, 'account_hash': ACCOUNT, 'source_reference': 'Exemplo inteiramente fictício',
                               'scenario_kind': 'synthetic', 'scenario': spec})
    return result
