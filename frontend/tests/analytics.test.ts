import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { decimal, emptyFilters, filterStatic, mean, money, recordsCsv, sum, units } from '../src/analytics.js';
import type { Dashboard } from '../src/types.js';

const source = JSON.parse(readFileSync(new URL('../../public/demo.json', import.meta.url), 'utf8')) as Dashboard;

test('decimais e arredondamento não usam soma em ponto flutuante', () => {
  assert.equal(sum([{ amount: '0.10000001' }, { amount: '-0.00000001' }]), '0.10000000');
  assert.equal(decimal(units('99999999999999999999.12345678')), '99999999999999999999.12345678');
  assert.equal(money('1333.50000000', 'USD'), 'US$ 1.333,50');
  assert.equal(money('1.00500000', 'USD'), 'US$ 1,01');
  assert.equal(mean(null, 0), null);
});
test('snapshot público contém exclusivamente o exemplo fictício completo', () => {
  assert.equal(source.metadata?.kind, 'synthetic');
  assert.equal(source.records.length, 84);
  assert.equal(source.summary?.total, '1333.50000000');
  assert.equal(sum(source.records), '1333.50000000');
});
test('filtros combinados têm a mesma referência esperada da API', () => {
  const result = filterStatic(source, { ...emptyFilters, date_from: '2026-01-05', date_to: '2026-01-06',
    service: 'Compute', region: 'sa-saopaulo-1', compartment: 'demo-compartment-0' });
  assert.equal(result.summary?.rows, 2);
  assert.equal(result.summary?.total, '21.00000000');
  assert.equal(result.daily.length, 2);
  assert.equal(result.services.length, 1);
});
test('busca é literal e altera o total, sem preencher ausências com zero', () => {
  const result = filterStatic(source, { ...emptyFilters, q: 'demo-v1-0-0-0-0' });
  assert.equal(result.summary?.total, '10.00000000');
  assert.equal(filterStatic(source, { ...emptyFilters, q: '%' }).summary?.total, null);
  assert.equal(filterStatic(source, { ...emptyFilters, date_from: '2026-02-01' }).status, 'no_matches');
});
test('paginação não perde nem repete referências', () => {
  const references: string[] = [];
  for (let page = 1; page <= 9; page++) references.push(...filterStatic(source, { ...emptyFilters, page }).records.map(row => row.reference_no));
  assert.equal(references.length, 84);
  assert.equal(new Set(references).size, 84);
});
test('moedas são isoladas e uma base observada não vira demonstração', () => {
  const mixed: Dashboard = structuredClone(source);
  mixed.options!.currencies.push('BRL');
  mixed.records[0].currency = 'BRL';
  assert.equal(filterStatic(mixed, { ...emptyFilters, currency: 'BRL' }).summary?.total, '10.00000000');
  mixed.metadata!.kind = 'observed';
  assert.throws(() => filterStatic(mixed, emptyFilters), /fictício/);
});
test('exportação mantém custo original e neutraliza fórmulas de planilha', () => {
  const row = { ...source.records[0], resource_id: '=HYPERLINK("x")', amount: '-0.00000001' };
  const output = recordsCsv([row]);
  assert.ok(output.includes('"\'=HYPERLINK(""x"")"'));
  assert.ok(output.includes('"-0.00000001"'));
});
test('datas invertidas e moedas desconhecidas são recusadas', () => {
  assert.throws(() => filterStatic(source, { ...emptyFilters, date_from: '2026-02-01', date_to: '2026-01-01' }));
  assert.throws(() => filterStatic(source, { ...emptyFilters, currency: 'EUR' }));
});
test('precisão de até 18 casas é preservada sem alterar o exemplo CSV de oito casas', () => {
  assert.equal(decimal(units('0.123456789012345678')), '0.123456789012345678');
  assert.equal(sum([{ amount: '0.123456789012345678' }, { amount: '0.000000000000000001' }]), '0.123456789012345679');
  assert.equal(money('1.005000000000000000'), 'US$ 1,01');
  assert.equal(sum([{ amount: '0.10000000' }]), '0.10000000');
});
test('compartimento ausente não vira um compartimento informado', () => {
  const data = structuredClone(source);
  data.records[0].compartment_id = null;
  const result = filterStatic(data, { ...emptyFilters, compartment: '__unknown__' });
  assert.equal(result.summary?.rows, 1);
  assert.equal(result.summary?.compartment_count, 0);
});
