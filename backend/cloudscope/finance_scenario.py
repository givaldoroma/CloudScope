"""Cenários locais fornecidos pelo operador, sem incorporá-los aos custos observados."""

import json
from pathlib import Path

from .databases import workspace_account
from .formats import DataError
from .projections import simulate
from .regional import atomic_json

ROOT = Path(__file__).resolve().parents[2]


def export_scenario(workspace, scenario, output):
    source, target = scenario.resolve(), output.resolve()
    for path in (source, target):
        if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / 'data'):
            raise DataError('Cenários locais devem ficar em data/, fora dos arquivos públicos.')
    if source == target or source.stat().st_size > 128 * 1024 or target.suffix.lower() != '.json' or target.name.lower() in ('manifest.json', 'last-attempt.json', 'regional-index.json', 'run.json', 'capture.json'):
        raise DataError('Origem ou destino de cenário inválido.')
    config = json.loads(source.read_text(encoding='utf-8-sig'))
    bound = workspace_account(workspace)
    if not bound or not isinstance(config, dict) or set(config) != {'version', 'account_hash', 'source_reference', 'scenario_kind', 'scenario'} or config['version'] != 1 or config['account_hash'] != bound or config['scenario_kind'] != 'synthetic':
        raise DataError('Cenário de outra conta ou formato desconhecido.')
    if not isinstance(config['source_reference'], str) or not config['source_reference'].strip() or len(config['source_reference']) > 500:
        raise DataError('Informe a referência local das premissas; não envie documentos ou dados ao Git.')
    if target.exists():
        previous = json.loads(target.read_text(encoding='utf-8'))
        if not isinstance(previous, dict) or previous.get('report_type') != 'CLOUDSCOPE_FINANCE_SCENARIO' or previous.get('account_hash') != config['account_hash']:
            raise DataError('O destino existente não é um cenário desta conta.')
    result = simulate(config['scenario'])
    result.update(report_type='CLOUDSCOPE_FINANCE_SCENARIO', account_hash=config['account_hash'],
                  source={'kind': 'synthetic_local_assumptions', 'reference': config['source_reference'], 'observed_balance_used': False})
    atomic_json(target, result)
    return {'status': 'projected', 'file': str(target), 'currency': result['currency'], 'cloud_queried': False,
            'observed_financial_data_modified': False}
