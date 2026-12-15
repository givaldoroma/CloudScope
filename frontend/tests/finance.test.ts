import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {financeFilters,filterFinance,simulateScenario,type Finance,type Projection} from '../src/finance.js';
const source=JSON.parse(readFileSync(new URL('../../public/finance-demo.json',import.meta.url),'utf8')) as Finance&{projection_examples:Projection[]};
test('catálogo público é fictício, separa moeda e não soma pai e linha',()=>{
 assert.equal(source.metadata?.kind,'synthetic');assert.equal(source.summary?.observed,6);assert.equal(source.summary?.lines_with_reported_balance,2);
 assert.ok(source.records.every(row=>row.subscription_id.startsWith('demo-')));
 assert.equal(filterFinance(source,{...financeFilters,currency:'BRL'}).summary?.observed,2);
 const parent=source.records.find(row=>row.record_id==='subscription:demo-sub-a')!;assert.equal(parent.available_amount,null);
 const unknown=source.records.find(row=>row.record_id==='service:demo-line-unknown')!;assert.equal(unknown.available_amount,null);
 assert.equal(source.records.find(row=>row.service_id==='demo-line-a')?.available_amount,'120.123456789123456789');
});
test('cenários estáticos coincidem integralmente com a referência decimal do backend',()=>{
 for(const expected of source.projection_examples){
  const result=simulateScenario(source.scenarios,expected.source.reference,source.scenarios.version,expected.inputs.daily_spend,expected.inputs.horizon_days,expected.inputs.contributions);
  assert.deepEqual(result,expected);assert.equal(result.source.observed_balance_used,false);
 }
});
test('moedas, páginas, formato e origem real são validados',()=>{
 const ids=new Set<string>();for(let page=1;page<=6;page++)filterFinance(source,{...financeFilters,page,page_size:1}).records.forEach(row=>ids.add(row.record_id));
 assert.equal(ids.size,6);assert.throws(()=>filterFinance(source,{...financeFilters,page:1.5}),/Paginação/);
 const real=structuredClone(source);real.metadata!.kind='partial';assert.throws(()=>filterFinance(real,financeFilters),/fictícios/);
 assert.throws(()=>simulateScenario(source.scenarios,'real-subscription',source.scenarios.version,'3',30),/fictício/);
 assert.throws(()=>simulateScenario(source.scenarios,'demo-usd','wrong','3',30),/desatualizado/);
});
test('aportes inválidos e horários não viram hipóteses silenciosas',()=>{
 const run=(events:Parameters<typeof simulateScenario>[5])=>simulateScenario(source.scenarios,'demo-usd',source.scenarios.version,'3',30,events);
 const event={id:'demo',date:'2026-01-18',amount:'40',source_reference:'Hipótese fictícia'};
 assert.throws(()=>run([event,event]),/identificador/);assert.throws(()=>run([{...event,date:'2026-02-01'}]),/vencimento/);
 assert.throws(()=>run([{...event,amount:'-1'}]),/inválido/);
 assert.throws(()=>simulateScenario(source.scenarios,'demo-usd',source.scenarios.version,'NaN',30),/inválido/);
 const zero=simulateScenario(source.scenarios,'demo-usd',source.scenarios.version,'0',7);assert.equal(zero.summary.closing_balance,'120.123456789123456789');
});
