"""Revisão de fatos do snapshot local; não certifica proteção ou recuperação."""

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .backups import backup_dashboard
from .databases import workspace_account
from .formats import DataError
from .ingest import parse_time
from .regional import atomic_json

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 32 * 1024 * 1024
EVIDENCE = {
    'AUTOMATIC_BACKUP_DISABLED': 'A configuração retornou backup automático desativado; outras rotinas podem existir.',
    'HISTORY_EMPTY': 'A listagem consultada concluiu sem registros; isso não comprova ausência de outras fontes.',
    'LATEST_RECORD_FAILED': 'O registro com início mais recente está FAILED; confira a data antes de avaliar a situação atual.',
    'CONFIGURATION_UNAVAILABLE': 'A configuração não tem consulta confirmada neste snapshot.',
    'HISTORY_UNAVAILABLE': 'O histórico não tem consulta confirmada; quantidade permanece desconhecida.',
    'HISTORY_SUMMARY_UNKNOWN': 'Há registros, mas os campos disponíveis não permitem identificar o último backup.',
    'POLICY_UNAVAILABLE': 'A consulta da política vinculada não foi confirmada; retenção não é presumida.',
    'PDB_PARENT_UNCONFIRMED': 'O PDB não tem referência do CDB corroborada; isso não significa ausência de backup.',
}
FIELDS = (
    'resource_id', 'display_name', 'resource_type', 'region', 'inventory_state',
    'evaluation_basis', 'parent_id', 'parent_name', 'observed_at', 'inventory_observed_at',
    'auto_backup_enabled', 'recovery_window_days', 'adb_retention_days',
    'long_term_retention_days', 'config_status', 'history_status', 'history_count',
    'latest_backup_state', 'latest_backup_started', 'latest_backup_ended', 'latest_active_ended',
    'failed_backup_count', 'policy_id', 'policy_status', 'policy_retention_days',
    'service_last_backup_at', 'service_last_failed_at',
)


def lifecycle_group(state):
    if state == 'AVAILABLE':
        return 'available'
    if state == 'STOPPED':
        return 'stopped'
    if state in ('TERMINATED', 'TERMINATING'):
        return 'terminated_or_terminating'
    return 'other_or_unknown'


def load_snapshot(store, account):
    first = backup_dashboard(store, expected_account=account, page_size=100)
    records = list(first['records'])
    if first['metadata'] is None:
        return first, records
    version = first['metadata']['version']
    total = first['pagination']['total']
    if total is None or total > 64_000:
        raise DataError('Revisão excede o limite ou tem contagem desconhecida.')
    for page in range(2, first['pagination']['pages'] + 1):
        current = backup_dashboard(store, expected_account=account, page=page, page_size=100)
        if not current['metadata'] or current['metadata']['version'] != version or current['pagination']['total'] != total:
            raise DataError('O snapshot mudou durante a revisão; gere novamente após a coleta concluir.')
        records.extend(current['records'])
    if len(records) != total or len({(r['region'], r['resource_id']) for r in records}) != total:
        raise DataError('Revisão incompleta ou com entidades duplicadas.')
    return first, records


def create_review(workspace, *, generated_at=None):
    account = workspace_account(workspace)
    view, source_records = load_snapshot(workspace.parent / 'backups', account)
    metadata = view['metadata']
    generated = parse_time(generated_at or datetime.now(timezone.utc).isoformat())
    coverage = (metadata or {}).get('regional_coverage') or (view['last_attempt'] or {}).get('regional_coverage') or []
    records = []
    for original in source_records:
        row = {key: original.get(key) for key in FIELDS}
        row['lifecycle_group'] = lifecycle_group(row['inventory_state'])
        codes = []
        if row['evaluation_basis'] == 'direct':
            if row['config_status'] != 'passed':
                codes.append('CONFIGURATION_UNAVAILABLE')
            elif row['auto_backup_enabled'] is False:
                codes.append('AUTOMATIC_BACKUP_DISABLED')
            if row['history_status'] != 'passed':
                codes.append('HISTORY_UNAVAILABLE')
            elif row['history_count'] == 0:
                codes.append('HISTORY_EMPTY')
            elif row['history_count'] and row['latest_backup_state'] is None:
                codes.append('HISTORY_SUMMARY_UNKNOWN')
            if row['latest_backup_state'] == 'FAILED':
                codes.append('LATEST_RECORD_FAILED')
            if row['policy_status'] == 'failed':
                codes.append('POLICY_UNAVAILABLE')
        elif row['evaluation_basis'] == 'parent_unknown':
            codes.append('PDB_PARENT_UNCONFIRMED')
        elif row['evaluation_basis'] == 'container_context' and row['config_status'] != 'passed':
            codes.append('CONFIGURATION_UNAVAILABLE')
        # Herança permanece contexto: não gera achados de banco independentes no PDB.
        row['findings'] = [{'code': code, 'evidence': EVIDENCE[code]} for code in codes]
        records.append(row)
    roots = [row for row in records if row['evaluation_basis'] == 'direct']
    groups = {}
    for group in ('available', 'stopped', 'terminated_or_terminating', 'other_or_unknown'):
        selected = [row for row in roots if row['lifecycle_group'] == group]
        groups[group] = {
            'databases': len(selected),
            'databases_with_findings': sum(bool(row['findings']) for row in selected),
            'finding_counts': dict(sorted(Counter(finding['code'] for row in selected for finding in row['findings']).items())),
        }
    timestamp = (metadata or {}).get('collected_at')
    seconds = int((datetime.fromisoformat(generated) - datetime.fromisoformat(parse_time(timestamp))).total_seconds()) if timestamp else None
    report = {
        'version': 1, 'report_type': 'CLOUDSCOPE_BACKUP_REVIEW', 'generated_at': generated,
        'account_hash': account, 'kind': (metadata or {}).get('kind'), 'data_status': view['status'],
        'source': {'profile': (metadata or {}).get('profile'), 'snapshot_version': (metadata or {}).get('version'),
                   'collected_at': timestamp, 'age_seconds': seconds if seconds is not None and seconds >= 0 else None,
                   'clock_review_required': seconds is not None and seconds < 0,
                   'last_attempt_status': (view['last_attempt'] or {}).get('status')},
        'assessment': {'rpo_target': None, 'rto_target': None, 'expected_retention_days': None,
                       'restore_tested': False, 'compliance': 'not_evaluated', 'complete_tenancy': False},
        'summary': {'observed_entities': len(records) if metadata else None,
                    'direct_databases': len(roots) if metadata else None,
                    'entities_with_findings': sum(bool(row['findings']) for row in records) if metadata else None,
                    'unconfirmed_pdb_parents': sum(row['evaluation_basis'] == 'parent_unknown' for row in records) if metadata else None,
                    'by_lifecycle': groups if metadata else None},
        'regional_coverage': coverage,
        'coverage_findings': [
            {'region': row['region'], 'status': row['status'], 'snapshot_available': row['snapshot_available'],
             'collected_at': row['collected_at'], 'attempted_at': row['attempted_at']}
            for row in coverage if not row['snapshot_available'] or row['status'] == 'retained'
        ],
        'records': records,
        'limits': [
            'Achados são fatos da fonte, não uma classificação de criticidade, conformidade ou recuperabilidade.',
            'A idade usa o horário de geração; não existe prazo de atualização nem RPO aprovado.',
            'Consulte a data por registro/região; a atualização local do conjunto não renova a observação OCI.',
            'A API não representa um catálogo exaustivo de Recovery Service, RMAN, bancos excluídos ou fontes externas.',
            'Flag automática nula em Autonomous Database permanece desconhecida e não significa desativação.',
            'O grupo AVAILABLE é o estado do banco no inventário; não confirma o estado dos nós ou a abertura dos PDBs.',
        ],
    }
    if metadata is None:
        report['limits'].append('Não há snapshot válido; contagens são desconhecidas, nunca zero.')
    return report


def export_review(workspace, output, *, generated_at=None):
    report = create_review(workspace, generated_at=generated_at)
    target = output.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / 'data'):
        raise DataError('Revisões devem ficar em data/, fora dos diretórios públicos.')
    if target.suffix.lower() != '.json' or target.name.lower() in ('manifest.json', 'last-attempt.json', 'regional-index.json', 'coverage.json', 'run.json', 'plan.json'):
        raise DataError('Informe um arquivo JSON próprio para a revisão, sem substituir catálogos ou checkpoints.')
    if target.exists():
        try:
            previous = json.loads(target.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            raise DataError('O destino existente não é uma revisão de backups.') from exc
        if not isinstance(previous, dict) or previous.get('report_type') != report['report_type'] or previous.get('account_hash') != report['account_hash'] or previous.get('kind') != report['kind']:
            raise DataError('O destino existente pertence a outra revisão, conta ou tipo.')
    raw = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    if len(raw) > MAX_BYTES:
        raise DataError('Revisão excede 32 MiB; nenhum relatório parcial foi publicado.')
    # Mesmo contrato de publicação atômica dos catálogos. Nenhum dado é enviado à OCI.
    atomic_json(target, report)
    return {'status': 'review_exported', 'file': str(target), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'data_status': report['data_status'], 'source_collected_at': report['source']['collected_at'],
            'summary': report['summary'], 'cloud_queried': False, 'restore_tested': False}
