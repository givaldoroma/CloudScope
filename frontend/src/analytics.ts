import type { CostRecord, Dashboard, Filters } from './types.js';

const SCALE = 1000000000000000000n;
export const emptyFilters: Filters = { date_from: '', date_to: '', service: '', region: '',
  compartment: '', currency: '', q: '', page: 1, page_size: 10 };

export function units(value: string): bigint {
  if (!/^-?\d+(\.\d{1,18})?$/.test(value)) throw new Error('Valor monetário inválido.');
  const negative = value.startsWith('-');
  const [integer, fraction = ''] = value.replace('-', '').split('.');
  const result = BigInt(integer) * SCALE + BigInt(fraction.padEnd(18, '0'));
  return negative ? -result : result;
}
export function decimal(value: bigint): string {
  const abs = value < 0n ? -value : value;
  const fraction = (abs % SCALE).toString().padStart(18, '0').replace(/0+$/, '').padEnd(8, '0');
  return `${value < 0n ? '-' : ''}${abs / SCALE}.${fraction}`;
}
export function sum(records: { amount: string }[]): string {
  return decimal(records.reduce((total, row) => total + units(row.amount), 0n));
}
export function money(value: string | null | undefined, currency = 'USD'): string {
  if (value == null) return '—';
  const amount = units(value);
  const abs = amount < 0n ? -amount : amount;
  const cents = (abs + 5000000000000000n) / 10000000000000000n;
  const symbol = ({ USD: 'US$', BRL: 'R$', EUR: '€' } as Record<string, string>)[currency] ?? currency;
  return `${amount < 0n ? '−' : ''}${symbol} ${(cents / 100n).toLocaleString('pt-BR')},${(cents % 100n).toString().padStart(2, '0')}`;
}
export function mean(value: string | null | undefined, days: number): string | null {
  return value != null && days > 0 ? decimal(units(value) / BigInt(days)) : null;
}
export function filterStatic(source: Dashboard, filters: Filters): Dashboard {
  if (!source.metadata || !source.options || source.metadata.kind !== 'synthetic') {
    throw new Error('A demonstração pública aceita somente o conjunto fictício.');
  }
  if (filters.date_from && filters.date_to && filters.date_from > filters.date_to) {
    throw new Error('A data inicial deve ser anterior ou igual à data final.');
  }
  const currency = filters.currency || source.metadata.selected_currency;
  if (!source.options.currencies.includes(currency)) throw new Error('Moeda não encontrada nesta base.');
  const query = filters.q.trim().toLocaleLowerCase();
  const rows = source.records.filter(row => row.currency === currency
    && (!filters.date_from || row.usage_start.slice(0, 10) >= filters.date_from)
    && (!filters.date_to || row.usage_start.slice(0, 10) <= filters.date_to)
    && (!filters.service || row.service === filters.service)
    && (!filters.region || (filters.region === '__unknown__' ? row.region === null : row.region === filters.region))
    && (!filters.compartment || (filters.compartment === '__unknown__' ? row.compartment_id === null : row.compartment_id === filters.compartment))
    && (!query || [row.reference_no, row.service, row.region, row.compartment_name, row.compartment_id, row.resource_id]
      .join(' ').toLocaleLowerCase().includes(query)))
    .sort((a, b) => a.usage_start.localeCompare(b.usage_start) || a.reference_no.localeCompare(b.reference_no));
  const days = [...new Set(rows.map(row => row.usage_start.slice(0, 10)))].sort();
  const services = [...new Set(rows.map(row => row.service))].map(service => {
    const group = rows.filter(row => row.service === service);
    return { service, amount: sum(group), rows: group.length };
  }).sort((a, b) => units(a.amount) > units(b.amount) ? -1 : units(a.amount) < units(b.amount) ? 1 : a.service.localeCompare(b.service));
  const pages = Math.ceil(rows.length / filters.page_size);
  const page = Math.min(filters.page, Math.max(1, pages));
  return { ...source, status: rows.length ? 'available' : 'no_matches',
    metadata: { ...source.metadata, selected_currency: currency },
    summary: { rows: rows.length, total: rows.length ? sum(rows) : null,
      service_count: services.length, region_count: new Set(rows.map(row => row.region).filter(v => v !== null)).size,
      compartment_count: new Set(rows.map(row => row.compartment_id).filter(value => value !== null)).size, days_with_records: days.length },
    daily: days.map(date => { const group = rows.filter(row => row.usage_start.startsWith(date));
      return { date, amount: sum(group), rows: group.length }; }), services,
    records: rows.slice((page - 1) * filters.page_size, page * filters.page_size),
    pagination: { page, page_size: filters.page_size, total: rows.length, pages } };
}

export function recordsCsv(records: CostRecord[]): string {
  const keys: (keyof CostRecord)[] = ['reference_no', 'usage_start', 'usage_end', 'service',
    'region', 'compartment_id', 'compartment_name', 'resource_id', 'currency', 'amount'];
  const quote = (value: string | null, monetary = false) => {
    let safe = value ?? '';
    // Neutraliza fórmulas de planilha em campos de texto; custos são decimais validados.
    if (!monetary && /^\s*[=+@\-\t\r]/.test(safe)) safe = "'" + safe;
    return `"${safe.replaceAll('"', '""')}"`;
  };
  return '\ufeff' + keys.join(',') + '\r\n' + records.map(row => keys.map(key =>
    quote(row[key], key === 'amount')).join(',')).join('\r\n');
}
