"""Cenário diário explícito; cálculo decimal não altera fatos observados."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json

from .formats import DataError

QUANTUM = Decimal('0.000000000000000001')


def demo_scenarios():
    records = [
        {'id': 'demo-usd', 'label': 'Créditos fictícios · USD', 'currency': 'USD', 'reference_date': '2026-01-12',
         'opening_balance': '120.123456789123456789', 'expires_on': '2026-02-01'},
        {'id': 'demo-brl', 'label': 'Créditos fictícios · BRL', 'currency': 'BRL', 'reference_date': '2026-01-12',
         'opening_balance': '250.000000000000000000', 'expires_on': '2026-02-01'},
    ]
    return {'kind': 'synthetic', 'version': hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest(), 'records': records}


def simulate_demo(scenario_id, version, daily_spend, horizon_days=30, contributions=None):
    source = demo_scenarios()
    selected = next((row for row in source['records'] if row['id'] == scenario_id), None)
    if not selected or version != source['version']:
        raise DataError('Cenário fictício desconhecido ou desatualizado.')
    spec = {key: selected[key] for key in ('currency', 'reference_date', 'opening_balance', 'expires_on')}
    spec.update(daily_spend=daily_spend, horizon_days=horizon_days, contributions=contributions if contributions is not None else [])
    result = simulate(spec)
    result['source'] = {'kind': 'synthetic', 'reference': selected['id'], 'version': source['version'], 'observed_balance_used': False}
    return result


def money(value):
    if not isinstance(value, str) or len(value) > 100:
        raise DataError('Informe valores monetários como texto decimal.')
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            number = Decimal(value)
            if not number.is_finite() or number.copy_abs() >= Decimal('1e20') or number.quantize(QUANTUM) != number:
                raise ValueError
            return number.quantize(QUANTUM)
    except (ValueError, InvalidOperation) as exc:
        raise DataError('Valor monetário inválido ou com mais de 18 casas decimais.') from exc


def day(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
        return parsed
    except (TypeError, ValueError) as exc:
        raise DataError('Data do cenário inválida: use AAAA-MM-DD.') from exc


def simulate(spec):
    required = {'currency', 'reference_date', 'opening_balance', 'expires_on', 'daily_spend', 'horizon_days', 'contributions'}
    if not isinstance(spec, dict) or set(spec) != required:
        raise DataError('Campos do cenário diferentes do contrato suportado.')
    import re
    if not isinstance(spec['currency'], str) or not re.fullmatch('[A-Z]{3}', spec['currency']):
        raise DataError('Moeda do cenário não informada ou inválida.')
    start = day(spec['reference_date'])
    expiry = day(spec['expires_on']) if spec['expires_on'] else None
    horizon = spec['horizon_days']
    if type(horizon) is not int or not 1 <= horizon <= 366:
        raise DataError('Horizonte deve estar entre 1 e 366 dias.')
    try:
        end = start + timedelta(days=horizon)
    except OverflowError as exc:
        raise DataError('Horizonte fora do calendário suportado.') from exc
    balance, rate = money(spec['opening_balance']), money(spec['daily_spend'])
    if balance < 0 or rate < 0:
        raise DataError('Saldo inicial e consumo do cenário devem ser não negativos.')
    events = spec['contributions']
    if not isinstance(events, list) or len(events) > 100:
        raise DataError('Lista de aportes previstos inválida.')
    amounts, ids = {}, set()
    with localcontext() as ctx:
        ctx.prec = 80
        for event in events:
            if not isinstance(event, dict) or set(event) != {'id', 'date', 'amount', 'source_reference'}:
                raise DataError('Campos de aporte previsto inválidos.')
            identifier, reference = event['id'], event['source_reference']
            if not isinstance(identifier, str) or not 1 <= len(identifier) <= 100 or identifier in ids or not isinstance(reference, str) or not reference.strip() or len(reference) > 500:
                raise DataError('Aporte precisa de identificador único e referência da premissa.')
            ids.add(identifier)
            when, value = day(event['date']), money(event['amount'])
            if not start < when <= end or expiry and when >= expiry or value < 0:
                raise DataError('Aporte deve ocorrer após a referência, dentro do horizonte e antes do vencimento modelado.')
            amounts[when] = amounts.get(when, Decimal(0)) + value
        rows, expired, uncovered, consumption, contributions = [], Decimal(0), Decimal(0), Decimal(0), Decimal(0)
        first_uncovered, zero_date, zero_reason = None, start.isoformat() if balance == 0 else None, 'initial_zero' if balance == 0 else None
        for offset in range(1, horizon + 1):
            current = start + timedelta(days=offset)
            opening = balance
            forfeited = balance if expiry and current >= expiry else Decimal(0)
            balance -= forfeited
            addition = amounts.get(current, Decimal(0))
            balance += addition
            deducted = min(balance, rate)
            shortfall = rate - deducted
            balance -= deducted
            expired += forfeited
            uncovered += shortfall
            consumption += rate
            contributions += addition
            if shortfall and first_uncovered is None:
                first_uncovered = current.isoformat()
            if balance == 0 and zero_date is None:
                zero_date, zero_reason = current.isoformat(), 'expiry' if forfeited else 'consumption'
            rows.append({'date': current.isoformat(), **{key: f'{value:.18f}' for key, value in {
                'opening_balance': opening, 'contribution': addition, 'expired_unused': forfeited,
                'projected_consumption': rate, 'deducted_from_balance': deducted, 'uncovered_amount': shortfall, 'closing_balance': balance}.items()}})
        return {'kind': 'projected', 'currency': spec['currency'], 'inputs': spec,
                'summary': {**{key: f'{value:.18f}' for key, value in {'closing_balance': balance, 'planned_contributions': contributions,
                    'projected_consumption': consumption, 'expired_unused': expired, 'uncovered_amount': uncovered}.items()},
                    'first_zero_balance_date': zero_date, 'zero_balance_reason': zero_reason, 'first_uncovered_date': first_uncovered},
                'daily': rows, 'assumptions': [
                    'Consumo diário constante informado pelo usuário; não é uma previsão oficial da Oracle.',
                    'O dia da referência não é projetado; o primeiro consumo ocorre no dia UTC seguinte.',
                    'Aportes são hipóteses e entram no início do dia; não comprovam créditos adquiridos.',
                    'No modelo diário, todo saldo remanescente expira no início da data expires_on, se informada.',
                    'Não há renovação, câmbio, impostos, preços futuros ou novas elegibilidades presumidos.',
                    'Valor sem cobertura é consumo do cenário sem saldo neste modelo; não é uma fatura nem cobrança confirmada.']}
