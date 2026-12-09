import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { filterInventory, inventoryFilters, type Inventory } from '../src/inventory.js';

const source = JSON.parse(readFileSync(new URL('../../public/inventory-demo.json', import.meta.url), 'utf8')) as Inventory;
test('inventário público contém somente os oito recursos fictícios internos', () => {
  assert.equal(source.metadata?.kind, 'synthetic');
  assert.equal(source.summary?.observed, 8);
  assert.equal(source.summary?.instances, 3);
  assert.equal(source.summary?.volumes, 5);
  assert.ok(source.records.every(row => row.resource_id.startsWith('demo-')));
});
test('tipo, região, estado e compartimento alteram registros e contagens juntos', () => {
  const result = filterInventory(source, { ...inventoryFilters, resource_type: 'Instance', region: 'sa-saopaulo-1', compartment: 'demo-compartment-0' });
  assert.equal(result.summary?.observed, 2);
  assert.equal(result.summary?.instances, 2);
  assert.equal(result.summary?.volumes, 0);
  assert.equal(filterInventory(source, { ...inventoryFilters, state: 'STOPPED' }).summary?.observed, 1);
});
test('busca literal e paginação não perdem recursos nem confundem vazio com ausência na conta', () => {
  assert.equal(filterInventory(source, { ...inventoryFilters, q: "' OR 1=1" }).status, 'no_matches');
  const ids = new Set<string>();
  for (let page = 1; page <= 4; page++) filterInventory(source, { ...inventoryFilters, page, page_size: 2 }).records.forEach(row => ids.add(row.resource_id));
  assert.equal(ids.size, 8);
});
test('modo público recusa inventário real e parâmetros de paginação inválidos', () => {
  const real = structuredClone(source);
  real.metadata!.kind = 'partial';
  assert.throws(() => filterInventory(real, inventoryFilters), /fictícios/);
  assert.throws(() => filterInventory(source, { ...inventoryFilters, page: 0 }), /Paginação/);
});
