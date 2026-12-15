"""Catálogo financeiro local independente dos custos, com valores exatos por linha."""

import hashlib
import json
import os
import re
import uuid
from pathlib import Path

import duckdb

from .databases import workspace_account
from .formats import DataError
from .ingest import parse_time, stamp, writer_lock
from .inventory import operations_summary
from .projections import money, demo_scenarios
from .regional import atomic_json, safe_parquet

ROOT = Path(__file__).resolve().parents[2]
PROFILE = 'oci-finance-v1'
MONEY = ('total_value', 'used_amount', 'available_amount', 'funded_allocation_value')
COLUMNS = ('record_id', 'record_type', 'subscription_id', 'service_id', 'display_name', 'currency', 'status', 'pricing_model',
           'time_start', 'time_end', *MONEY, 'source', 'detail_status', 'contract_id')
SCHEMA = ', '.join(key + (' DECIMAL(38,18)' if key in MONEY else ' VARCHAR') for key in COLUMNS)
OPS = {'ListRegionSubscriptions', 'ListOrganizationSubscriptions', 'ListSubscriptions'}


def record_failure(workspace, error):
    account = workspace_account(workspace)
    if not account or not isinstance(error, dict) or error.get('status') != 'failed':
        raise DataError('Conta ou diagnóstico financeiro não informado.')
    code, status = error.get('code'), error.get('http_status')
    if not isinstance(code, str) or not re.fullmatch('[A-Za-z0-9_]{1,100}', code) or status is not None and type(status) is not int:
        raise DataError('Diagnóstico financeiro não sanitizado.')
    store = workspace.parent / 'finance'
    if store.resolve().is_relative_to(ROOT) and not store.resolve().is_relative_to(ROOT / 'data'):
        raise DataError('Diagnósticos financeiros devem ficar em data/.')
    with writer_lock(store):
        path = store / 'manifest.json'
        previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
        if previous and (previous['account_hash'] != account or previous['profile'] != PROFILE):
            raise DataError('Diagnóstico pertence a outra conta ou perfil.')
        operation = {'operation': 'FinanceCollector', 'region': 'unknown', 'status': 'failed', 'code': code,
                     'http_status': status, 'calls': 1}
        attempt = {'account_hash': account, 'kind': previous['kind'] if previous else 'partial', 'checked_at': stamp(),
                   'status': 'failed', 'operations': [operation]}
        atomic_json(store / 'last-attempt.json', attempt)
    return {'status': 'retained_previous' if previous else 'diagnostic_only', 'published': False, 'rows': None}


def validate_capture(folder, account):
    paths = [folder / 'capture.json', folder / 'records.json']
    if any(path.stat().st_size > 8 * 1024 * 1024 for path in paths):
        raise DataError('Captura financeira excede 8 MiB.')
    meta_raw, raw = [path.read_bytes() for path in paths]
    meta, records = json.loads(meta_raw), json.loads(raw)
    if meta.get('version') != 1 or meta.get('source_type') != 'OCI_ONESUBSCRIPTION' or meta.get('data_kind') not in ('partial', 'synthetic') or meta.get('cloud_modified') is not False or meta.get('legal_document_verified') is not False:
        raise DataError('Contrato financeiro somente leitura inválido.')
    if not isinstance(meta.get('account_hash'), str) or not re.fullmatch('[a-f0-9]{64}', meta['account_hash']) or account and meta['account_hash'] != account:
        raise DataError('Finanças pertencem a outra conta.')
    if hashlib.sha256(raw).hexdigest() != meta.get('sha256') or not isinstance(records, list) or len(records) > 1000 or meta.get('rows') != len(records):
        raise DataError('Hash ou contagem financeira divergente.')
    if type(meta.get('capture_complete')) is not bool or not isinstance(meta.get('region'), str):
        raise DataError('Diagnóstico financeiro inválido.')
    parse_time(meta['collected_at'])
    operations = operations_summary(meta.get('operations'), OPS, 300)
    proof = {(op['operation'], op.get('resource_id'), op['status']) for op in meta['operations']}
    if any(op['region'] != meta['region'] for op in meta['operations']):
        raise DataError('Operação financeira fora da região declarada.')
    indexed = {}
    for row in records:
        if not isinstance(row, dict) or set(row) != set(COLUMNS):
            raise DataError('Campos financeiros inesperados; contatos e dados de pagamento não fazem parte do catálogo.')
        for key, value in row.items():
            if value is not None and (not isinstance(value, str) or len(value) > 500):
                raise DataError('Campo financeiro inválido; dinheiro precisa ser texto decimal.')
        identifier = row['record_id']
        if not identifier or identifier in indexed or not row['subscription_id']:
            raise DataError('Identificador financeiro ausente ou duplicado.')
        indexed[identifier] = row
        if row['currency'] is not None and not re.fullmatch('[A-Z]{3}', row['currency']):
            raise DataError('Moeda financeira inválida.')
        if any(row[key] is not None for key in MONEY) and not row['currency']:
            raise DataError('Valor financeiro sem moeda; captura não será publicada.')
        for key in MONEY:
            if row[key] is not None:
                row[key] = f'{money(row[key]):.18f}'
        for key in ('time_start', 'time_end'):
            if row[key]:
                row[key] = parse_time(row[key])
        if row['time_start'] and row['time_end'] and row['time_start'] >= row['time_end']:
            raise DataError('Vigência financeira inválida.')
        if row['record_type'] == 'Subscription':
            if identifier != 'subscription:' + row['subscription_id'] or row['service_id'] is not None or row['source'] != 'ListOrganizationSubscriptions' or row['detail_status'] != 'index' or any(row[key] is not None for key in ('used_amount', 'available_amount', 'funded_allocation_value', 'contract_id')):
                raise DataError('Assinatura de índice não pode receber saldo ou contrato presumido.')
        elif row['record_type'] == 'SubscribedService':
            if not row['service_id'] or identifier != 'service:' + row['service_id'] or row['source'] != 'ListSubscriptions' or row['detail_status'] != 'summary' or row['contract_id'] is not None:
                raise DataError('Linha financeira sem origem comprovada.')
            if meta['capture_complete'] and ('ListSubscriptions', row['subscription_id'], 'passed') not in proof:
                raise DataError('Linha financeira sem consulta de sua assinatura.')
        else:
            raise DataError('Tipo financeiro desconhecido.')
    for row in records:
        if row['record_type'] == 'SubscribedService':
            parent = indexed.get('subscription:' + row['subscription_id'])
            if not parent or parent['record_type'] != 'Subscription' or parent['currency'] != row['currency']:
                raise DataError('Linha e assinatura financeira incompatíveis.')
    if meta['capture_complete']:
        if ('ListOrganizationSubscriptions', None, 'passed') not in proof or any(op['status'] != 'passed' for op in meta['operations']):
            raise DataError('Descoberta financeira não concluída.')
        if any(('ListSubscriptions', row['subscription_id'], 'passed') not in proof for row in records if row['record_type'] == 'Subscription'):
            raise DataError('Assinatura sem consulta concluída.')
        parents = [row for row in records if row['record_type'] == 'Subscription']
        if not any(op['operation'] == 'ListOrganizationSubscriptions' and op.get('returned') == len(parents) for op in meta['operations']):
            raise DataError('Contagem de assinaturas diverge da consulta.')
        for parent in parents:
            count = sum(row['record_type'] == 'SubscribedService' and row['subscription_id'] == parent['subscription_id'] for row in records)
            if not any(op['operation'] == 'ListSubscriptions' and op.get('resource_id') == parent['subscription_id'] and op.get('returned') == count for op in meta['operations']):
                raise DataError('Contagem de linhas diverge da consulta da assinatura.')
    return meta, records, operations, hashlib.sha256(meta_raw + raw).hexdigest()


def import_finance(folder, store, expected_account=None):
    meta, records, operations, digest = validate_capture(folder, expected_account)
    for path in (folder.resolve(), store.resolve()):
        if meta['data_kind'] != 'synthetic' and path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / 'data'):
            raise DataError('Finanças reais devem ficar em data/.')
    with writer_lock(store):
        previous_path = store / 'manifest.json'
        previous = json.loads(previous_path.read_text(encoding='utf-8')) if previous_path.exists() else None
        attempt_path = store / 'last-attempt.json'
        old_attempt = json.loads(attempt_path.read_text(encoding='utf-8')) if attempt_path.exists() else None
        for existing in (previous, old_attempt):
            if existing and (existing['account_hash'] != meta['account_hash'] or existing['kind'] != meta['data_kind']):
                raise DataError('Catálogo financeiro de outra conta ou tipo.')
        if previous and (previous['profile'] != PROFILE or parse_time(meta['collected_at']) < parse_time(previous['current']['collected_at'])):
            raise DataError('Perfil financeiro incompatível ou captura anterior ao snapshot ativo.')
        attempt = {'account_hash': meta['account_hash'], 'kind': meta['data_kind'], 'checked_at': meta['collected_at'],
                   'operations': operations, 'status': 'pending' if meta['capture_complete'] else 'failed'}
        atomic_json(attempt_path, attempt)
        if not meta['capture_complete']:
            return {'status': 'retained_previous' if previous else 'diagnostic_only', 'published': False, 'rows': None}
        if previous and any(item['capture_hash'] == digest for item in previous['snapshots']):
            attempt['status'] = 'passed'; atomic_json(attempt_path, attempt)
            return {'status': 'already_imported', 'published': True, 'rows': previous['current']['rows']}
        uid = uuid.uuid4().hex
        pending = store / ('.pending-' + uid + '.parquet')
        try:
            with duckdb.connect(':memory:') as connection:
                connection.execute('CREATE TABLE finance (' + SCHEMA + ')')
                values = [[money(row[key]) if key in MONEY and row[key] is not None else row[key] for key in COLUMNS] for row in records]
                if values:
                    connection.executemany('INSERT INTO finance VALUES (' + ','.join('?' for _ in COLUMNS) + ')', values)
                connection.sql('SELECT * FROM finance ORDER BY record_id').write_parquet(str(pending), compression='zstd')
                expected = sorted(values, key=lambda row: row[0])
                if connection.read_parquet(str(pending)).order('record_id').fetchall() != [tuple(row) for row in expected]:
                    raise DataError('Reconciliação integral das finanças falhou.')
            relative = 'parquet/' + uid + '.parquet'
            (store / 'parquet').mkdir(exist_ok=True)
            os.replace(pending, store / relative)
            current = {'capture_hash': digest, 'parquet': relative, 'rows': len(records), 'collected_at': meta['collected_at'],
                       'region': meta['region'], 'operations': operations}
            manifest = previous or {'version': 1, 'profile': PROFILE, 'account_hash': meta['account_hash'], 'kind': meta['data_kind'], 'snapshots': []}
            manifest['snapshots'].append(current)
            manifest.update(current=current, updated_at=stamp())
            atomic_json(previous_path, manifest)
            attempt['status'] = 'passed'; atomic_json(attempt_path, attempt)
        finally:
            pending.unlink(missing_ok=True)
    return {'status': 'imported', 'published': True, 'rows': len(records)}


def finance_dashboard(store, *, expected_account=None, currency=None, record_type=None, record_id=None, page=1, page_size=20):
    if page < 1 or not 1 <= page_size <= 100:
        raise DataError('Paginação financeira inválida.')
    path = store / 'manifest.json'
    manifest = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    attempt_path = store / 'last-attempt.json'
    attempt = json.loads(attempt_path.read_text(encoding='utf-8')) if attempt_path.exists() else None
    for item in (manifest, attempt):
        if item and expected_account and item['account_hash'] != expected_account:
            raise DataError('Catálogo financeiro pertence a outra conta.')
    public_attempt = {key: attempt[key] for key in ('checked_at', 'status', 'operations')} if attempt else None
    if not manifest:
        return {'status': 'failed' if attempt else 'no_data', 'metadata': None, 'last_attempt': public_attempt,
                'options': None, 'summary': None, 'records': [], 'scenarios': demo_scenarios(), 'pagination': {'page': 1, 'page_size': page_size, 'total': None, 'pages': 0}}
    if manifest.get('profile') != PROFILE or manifest.get('version') != 1:
        raise DataError('Perfil financeiro desconhecido.')
    current = manifest['current']
    with duckdb.connect(':memory:') as connection:
        connection.read_parquet(str(safe_parquet(store, current['parquet']))).create_view('finance')
        options = {'currencies': [row[0] for row in connection.sql('SELECT DISTINCT currency FROM finance WHERE currency IS NOT NULL ORDER BY 1').fetchall()],
                   'types': ['Subscription', 'SubscribedService']}
        clauses, args = [], []
        for field, value in (('currency', currency), ('record_type', record_type), ('record_id', record_id)):
            if value:
                clauses.append(field + '=?'); args.append(value)
        where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
        counts = connection.execute("SELECT count(*),count(DISTINCT subscription_id),count(*) FILTER(WHERE record_type='SubscribedService'),count(*) FILTER(WHERE record_type='SubscribedService' AND available_amount IS NOT NULL) FROM finance" + where, args).fetchone()
        pages = (counts[0] + page_size - 1) // page_size
        selected = min(page, max(1, pages))
        cursor = connection.execute('SELECT ' + ','.join('cast(' + key + ' AS VARCHAR) AS ' + key if key in MONEY else key for key in COLUMNS) + ' FROM finance' + where + ' ORDER BY record_id LIMIT ? OFFSET ?', [*args, page_size, (selected - 1) * page_size])
        names = [item[0] for item in cursor.description]
        records = [dict(zip(names, row)) for row in cursor.fetchall()]
    return {'status': 'available' if counts[0] else 'no_matches' if any((currency, record_type, record_id)) else 'empty_catalog',
            'metadata': {'kind': manifest['kind'], 'profile': PROFILE, 'source_type': 'OCI_ONESUBSCRIPTION',
                         'collected_at': current['collected_at'], 'version': current['capture_hash'], 'region': current['region'],
                         'operations': current['operations'], 'complete_tenancy': False, 'legal_document_verified': False,
                         'balance_scope': 'subscribed_service_line', 'costs_deducted_automatically': False},
            'last_attempt': public_attempt, 'options': options,
            'summary': dict(zip(('observed', 'subscriptions', 'services', 'lines_with_reported_balance'), counts)),
            'records': records, 'scenarios': demo_scenarios(), 'pagination': {'page': selected, 'page_size': page_size, 'total': counts[0], 'pages': pages}}
