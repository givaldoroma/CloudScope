"""OneSubscription somente leitura; valores monetários são strings da fonte."""

import hashlib
import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from oci_reader import safe_error, utc_now

ROOT = Path(__file__).resolve().parents[1]
MONEY = ('total_value', 'used_amount', 'available_amount', 'funded_allocation_value')


def raw_get(client, path, operation, **params):
    response = client.base_client.call_api(path, 'GET', query_params=params, header_params={'accept': 'application/json'},
                                         response_type='stream', operation_name=operation)
    chunks, size = [], 0
    try:
        for chunk in response.data.iter_content(chunk_size=65536):
            size += len(chunk)
            if size > 2 * 1024 * 1024:
                raise ValueError('Página financeira excedeu 2 MiB.')
            chunks.append(chunk)
    finally:
        response.data.close()
    value = json.loads(b''.join(chunks), parse_float=Decimal)
    if not isinstance(value, list):
        raise ValueError('Formato de listagem financeira desconhecido.')
    return SimpleNamespace(data=value, headers=response.headers)


def textual(value):
    if value is None or isinstance(value, str):
        return value
    if type(value) is int:
        return str(value)
    if isinstance(value, Decimal):
        return format(value, 'f')
    raise ValueError('Dinheiro não foi preservado como decimal exato.')


def pages(call, *args, **options):
    records, page, seen = [], None, set()
    for _ in range(10):
        result = call(*args, limit=100, **options, **({'page': page} if page else {}))
        records.extend(result.data)
        if len(records) > 1000:
            raise ValueError('Limite de registros financeiros excedido.')
        page = result.headers.get('opc-next-page')
        if not page:
            return records
        if page in seen:
            raise ValueError('Paginação financeira repetida.')
        seen.add(page)
    raise ValueError('Consulta financeira incompleta por limite de páginas.')


def collect_finance(reader, output):
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / 'data'):
        raise ValueError('Finanças reais devem ficar em data/.')
    folder = target / uuid.uuid4().hex
    folder.mkdir(parents=True)
    rows, operations, complete, region = [], [], False, reader.region
    current_operation, current_id = 'ListRegionSubscriptions', None
    try:
        identity = reader.client(reader.oci.identity.IdentityClient, reader.region)
        regions = identity.list_region_subscriptions(reader.tenancy).data
        homes = [item.region_name for item in regions if item.is_home_region and item.status == 'READY']
        if len(homes) != 1:
            raise ValueError('Home region financeira não confirmada.')
        region = homes[0]
        operations.append({'operation': current_operation, 'region': region, 'status': 'passed'})
        current_operation = 'ListOrganizationSubscriptions'
        org = reader.client(reader.oci.onesubscription.OrganizationSubscriptionClient, region)
        def listing_organizations(**kwargs):
            return raw_get(org, '/organizationSubscription', 'list_organization_subscriptions', compartmentId=reader.tenancy, **kwargs)
        subscriptions = pages(listing_organizations)
        if len(subscriptions) > 100 or len({s['id'] for s in subscriptions}) != len(subscriptions):
            raise ValueError('Assinaturas repetidas ou acima do limite de cem.')
        operations.append({'operation': current_operation, 'region': region, 'status': 'passed', 'returned': len(subscriptions)})
        client = reader.client(reader.oci.onesubscription.SubscriptionClient, region)
        for sub in subscriptions:
            base = {'record_id': 'subscription:' + sub['id'], 'record_type': 'Subscription', 'subscription_id': sub['id'],
                    'service_id': None, 'display_name': sub.get('serviceName'), 'currency': (sub.get('currency') or {}).get('isoCode'),
                    'status': sub.get('status'), 'pricing_model': None, 'time_start': sub.get('timeStart'),
                    'time_end': sub.get('timeEnd'), 'total_value': textual(sub.get('totalValue')),
                    'used_amount': None, 'available_amount': None, 'funded_allocation_value': None,
                    'source': 'ListOrganizationSubscriptions', 'detail_status': 'index', 'contract_id': None}
            rows.append(base)
            current_operation, current_id = 'ListSubscriptions', sub['id']
            def listing_subscription(**kwargs):
                return raw_get(client, '/subscriptions', 'list_subscriptions', compartmentId=reader.tenancy,
                               subscriptionId=sub['id'], isCommitInfoRequired=True, **kwargs)
            details = pages(listing_subscription)
            count = 0
            for detail in details:
                currency = (detail.get('currency') or {}).get('isoCode')
                for service in detail.get('subscribedServices') or []:
                    money = {key: textual(service.get(wire)) for key, wire in zip(MONEY, ('totalValue', 'usedAmount', 'availableAmount', 'fundedAllocationValue'))}
                    row = dict(base, record_id='service:' + service['id'], record_type='SubscribedService', service_id=service['id'],
                               currency=currency, status=service.get('status'), pricing_model=service.get('pricingModel'),
                               time_start=service.get('timeStart'), time_end=service.get('timeEnd'),
                               source='ListSubscriptions', detail_status='summary', **money)
                    rows.append(row)
                    count += 1
            operations.append({'operation': current_operation, 'resource_id': sub['id'], 'region': region, 'status': 'passed', 'returned': count})
            if len(rows) > 1000:
                raise ValueError('Catálogo financeiro excedeu mil registros.')
        if len({row['record_id'] for row in rows}) != len(rows):
            raise ValueError('Linhas financeiras duplicadas.')
        complete = True
    except Exception as exc:
        operations.append({'operation': current_operation, 'resource_id': current_id, 'region': region, **safe_error(exc)})
        if getattr(exc, 'status', None) == 401:
            raise
    raw = json.dumps(rows, ensure_ascii=False, sort_keys=True).encode('utf-8')
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('Captura financeira excedeu 8 MiB.')
    (folder / 'records.json').write_bytes(raw)
    meta = {'version': 1, 'source_type': 'OCI_ONESUBSCRIPTION', 'data_kind': 'partial', 'account_hash': reader.account_hash,
            'collected_at': utc_now(), 'region': region, 'capture_complete': complete, 'rows': len(rows),
            'sha256': hashlib.sha256(raw).hexdigest(), 'operations': operations, 'cloud_modified': False,
            'legal_document_verified': False, 'complete_tenancy': False}
    (folder / 'capture.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'status': 'captured' if complete else 'diagnostic_only', 'capture': str(folder), 'rows': len(rows), 'read_only': True}
