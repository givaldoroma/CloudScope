import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {filterInventory,inventoryFilters,type Inventory} from '../src/inventory.js';
import {filterDatabases,databaseFilters,type Databases} from '../src/databases.js';

const core=JSON.parse(readFileSync(new URL('../../public/inventory-demo.json',import.meta.url),'utf8')) as Inventory;
const banks=JSON.parse(readFileSync(new URL('../../public/database-demo.json',import.meta.url),'utf8')) as Databases;
test('cobertura pública distingue consulta vazia de região não consultada',()=>{
  const empty=filterInventory(core,{...inventoryFilters,region:'eu-frankfurt-1'});
  const unknown=filterInventory(core,{...inventoryFilters,region:'us-phoenix-1'});
  assert.equal(empty.status,'empty_index');assert.equal(empty.summary?.observed,0);
  assert.equal(unknown.status,'no_data');assert.equal(unknown.summary,null);assert.equal(unknown.pagination.total,null);
});
test('bancos mantêm datas por região e desconhecimento sem zerar contagens',()=>{
  assert.equal(banks.metadata?.regional_coverage?.length,4);
  const unknown=filterDatabases(banks,{...databaseFilters,region:'us-phoenix-1'});
  assert.equal(unknown.summary,null);
  assert.equal(filterDatabases(banks,{...databaseFilters,region:'eu-frankfurt-1'}).summary?.observed,0);
  assert.ok(banks.records.every(row=>row.observed_at?.startsWith('2026-01-12')));
});
