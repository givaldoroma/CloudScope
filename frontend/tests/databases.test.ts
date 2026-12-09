import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { databaseFilters, filterDatabases, type Databases } from '../src/databases.js';

const source=JSON.parse(readFileSync(new URL('../../public/database-demo.json',import.meta.url),'utf8')) as Databases;
test('bancos públicos têm dez registros fictícios e categorias não aditivas explícitas',()=>{
  assert.equal(source.metadata?.kind,'synthetic');
  assert.equal(source.summary?.observed,10);
  assert.equal(source.summary?.databases,7);
  assert.equal(source.summary?.cdbs,3);
  assert.equal(source.summary?.pdbs,3);
  assert.ok(source.records.every(row=>row.resource_id.startsWith('demo-')));
});
test('filtro de CDB reúne o contêiner e seus PDBs sem duplicar registros',()=>{
  const result=filterDatabases(source,{...databaseFilters,container:'demo-cdb-a'});
  assert.equal(result.summary?.observed,3);
  assert.equal(result.summary?.cdbs,1);
  assert.equal(result.summary?.pdbs,2);
  assert.equal(filterDatabases(source,{...databaseFilters,classification:'CDB'}).summary?.cdbs,3);
});
test('classificação desconhecida e detalhe não confirmado não viram não CDB',()=>{
  const unknown=filterDatabases(source,{...databaseFilters,classification:'UNKNOWN'});
  assert.equal(unknown.summary?.observed,1);
  assert.equal(unknown.records[0].is_cdb,null);
  assert.equal(filterDatabases(source,{...databaseFilters,classification:'NON_CDB'}).summary?.observed,1);
  assert.equal(filterDatabases(source,{...databaseFilters,detail_status:'failed'}).summary?.observed,1);
});
test('busca literal, paginação e autônomos preservam escopo e vínculos',()=>{
  assert.equal(filterDatabases(source,{...databaseFilters,q:"' OR 1=1"}).status,'no_matches');
  assert.equal(filterDatabases(source,{...databaseFilters,classification:'AUTONOMOUS'}).summary?.observed,2);
  const ids=new Set<string>();
  for(let page=1;page<=5;page++)filterDatabases(source,{...databaseFilters,page,page_size:2}).records.forEach(row=>ids.add(row.resource_id));
  assert.equal(ids.size,10);
});
test('demonstração recusa base real e não apresenta dados inexistentes como SQL confirmado',()=>{
  const real=structuredClone(source);real.metadata!.kind='partial';
  assert.throws(()=>filterDatabases(real,databaseFilters),/fictícios/);
  assert.equal(source.metadata?.sql_used,false);
  assert.throws(()=>filterDatabases(source,{...databaseFilters,page:1.5}),/Paginação/);
});
