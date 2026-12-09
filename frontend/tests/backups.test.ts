import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {autoName,filterProtection,protectionFilters,type Protection} from '../src/backups.js';
const source=JSON.parse(readFileSync(new URL('../../public/backup-demo.json',import.meta.url),'utf8')) as Protection;
test('proteção pública usa somente seis entidades fictícias sem certificação de restore',()=>{
 assert.equal(source.summary?.observed,6);assert.equal(source.metadata?.restore_tested,false);assert.equal(source.metadata?.rpo_target,null);
 assert.ok(source.records.every(row=>row.resource_id.startsWith('demo-')));
 const adb=source.records.find(row=>row.resource_type==='AutonomousDatabase')!;
 assert.equal(adb.auto_backup_enabled,null);assert.equal(adb.backups?.[0].is_restorable,true);assert.equal(adb.restore_tested,false);
 assert.notEqual(autoName(null),autoName(false));
});
test('PDB herda referência sem aumentar a quantidade de bancos com backup',()=>{
 const pdb=filterProtection(source,{...protectionFilters,basis:'inherited'});
 assert.equal(pdb.summary?.observed,1);assert.equal(pdb.summary?.with_active_backup,0);assert.equal(pdb.records[0].history_count,null);
 const root=source.records.find(row=>row.resource_id==='demo-db-a')!;assert.equal(root.latest_backup_state,'FAILED');assert.ok(root.latest_active_ended);
});
test('filtros, paginação e regiões sem observação não inventam zero',()=>{
 assert.equal(filterProtection(source,{...protectionFilters,auto:'disabled'}).summary?.observed,1);
 assert.equal(filterProtection(source,{...protectionFilters,state:'TERMINATED'}).summary?.observed,0);
 assert.equal(filterProtection(source,{...protectionFilters,q:"' OR 1=1"}).pagination.total,0);
 assert.equal(filterProtection(source,{...protectionFilters,region:'us-phoenix-1'}).summary,null);
 assert.equal(filterProtection(source,{...protectionFilters,region:'eu-frankfurt-1'}).summary?.observed,0);
 const ids=new Set<string>();for(let page=1;page<=6;page++)filterProtection(source,{...protectionFilters,page,page_size:1}).records.forEach(row=>ids.add(row.resource_id));
 assert.equal(ids.size,6);assert.throws(()=>filterProtection(source,{...protectionFilters,page:1.5}),/Paginação/);
 const real=structuredClone(source);real.metadata!.kind='partial';assert.throws(()=>filterProtection(real,protectionFilters),/fictícios/);
});
