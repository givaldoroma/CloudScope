import { filterStatic } from './analytics';
import type { CostRecord, Dashboard, Filters } from './types';
import { filterInventory, type Inventory, type InventoryFilters } from './inventory';
import { filterDatabases, type Databases, type DatabaseFilters } from './databases';
import {filterProtection,type Protection,type ProtectionFilters} from './backups';
import {filterFinance,simulateScenario,type Finance,type FinanceFilters,type ScenarioSet,type Contribution,type Projection} from './finance';

export const staticMode = import.meta.env.MODE === 'demo';
let publicData: Promise<Dashboard> | undefined;
async function readResponse(response: Response): Promise<Dashboard> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Não foi possível consultar os dados. Confira os filtros e a aplicação local.');
  }
  return response.json();
}
export async function loadDashboard(filters: Filters, signal?: AbortSignal): Promise<Dashboard> {
  if (staticMode) {
    publicData ??= fetch(new URL('demo.json', document.baseURI)).then(readResponse).catch(error => {
      publicData = undefined; throw error;
    });
    return filterStatic(await publicData, filters);
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value !== '') params.set(key, String(value));
  return readResponse(await fetch(`/api/dashboard?${params}`, { signal, cache: 'no-store' }));
}
export async function exportRecords(filters: Filters, version: string): Promise<CostRecord[]> {
  const rows: CostRecord[] = [];
  for (let page = 1; ; page++) {
    const response = await loadDashboard({ ...filters, page, page_size: 100 });
    if (response.metadata?.version !== version) throw new Error('A base mudou durante a exportação. Atualize o painel e tente novamente.');
    rows.push(...response.records);
    if (page >= response.pagination.pages) break;
  }
  return rows;
}

let inventoryDemo: Promise<Inventory> | undefined;
export async function loadInventory(filters: InventoryFilters, signal?: AbortSignal): Promise<Inventory> {
  if (staticMode) {
    inventoryDemo ??= fetch(new URL('inventory-demo.json', document.baseURI)).then(async response => {
      if (!response.ok) throw new Error('Inventário fictício indisponível.');
      return response.json() as Promise<Inventory>;
    }).catch(error => { inventoryDemo = undefined; throw error; });
    return filterInventory(await inventoryDemo, filters);
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value !== '') params.set(key, String(value));
  const response = await fetch(`/api/inventory?${params}`, { signal, cache: 'no-store' });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Não foi possível consultar o inventário local.');
  }
  return response.json();
}

let databaseDemo: Promise<Databases> | undefined;
export async function loadDatabases(filters: DatabaseFilters, signal?: AbortSignal): Promise<Databases> {
  if (staticMode) {
    databaseDemo ??= fetch(new URL('database-demo.json', document.baseURI)).then(async response => {
      if (!response.ok) throw new Error('Exemplo de bancos indisponível.');
      return response.json() as Promise<Databases>;
    }).catch(error => { databaseDemo = undefined; throw error; });
    return filterDatabases(await databaseDemo, filters);
  }
  const params = new URLSearchParams();
  for (const [key,value] of Object.entries(filters)) if (value !== '') params.set(key,String(value));
  const response = await fetch(`/api/databases?${params}`, {signal,cache:'no-store'});
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : 'Não foi possível consultar os bancos.');
  }
  return response.json();
}

let backupDemo:Promise<Protection>|undefined;
export async function loadProtection(filters:ProtectionFilters,signal?:AbortSignal,resource?:{id:string;region:string}):Promise<Protection>{
 if(staticMode){
  backupDemo??=fetch(new URL('backup-demo.json',document.baseURI)).then(async response=>{if(!response.ok)throw new Error('Exemplo de proteção indisponível.');return response.json() as Promise<Protection>;}).catch(error=>{backupDemo=undefined;throw error;});
  const source=await backupDemo;
  if(source.metadata?.kind!=='synthetic')throw new Error('A demonstração aceita somente dados fictícios.');
  if(resource)return {...source,records:source.records.filter(row=>row.resource_id===resource.id&&row.region===resource.region)};
  return filterProtection(source,filters);
 }
 const params=new URLSearchParams();
 for(const [key,value]of Object.entries(filters))if(value!=='')params.set(key,String(value));
 if(resource){params.set('resource_id',resource.id);params.set('region',resource.region);}
 const response=await fetch(`/api/backups?${params}`,{signal,cache:'no-store'});
 if(!response.ok){const error=await response.json().catch(()=>({}));throw new Error(typeof error.detail==='string'?error.detail:'Proteção indisponível.');}
 return response.json();
}

let financeDemo:Promise<Finance>|undefined;
export async function loadFinance(filters:FinanceFilters,signal?:AbortSignal):Promise<Finance>{
 if(staticMode){
  financeDemo??=fetch(new URL('finance-demo.json',document.baseURI)).then(async response=>{if(!response.ok)throw new Error('Exemplo financeiro indisponível.');return response.json() as Promise<Finance>;}).catch(error=>{financeDemo=undefined;throw error;});
  return filterFinance(await financeDemo,filters);
 }
 const params=new URLSearchParams();for(const [key,value]of Object.entries(filters))if(value!=='')params.set(key,String(value));
 const response=await fetch(`/api/finance?${params}`,{signal,cache:'no-store'});
 if(!response.ok){const error=await response.json().catch(()=>({}));throw new Error(typeof error.detail==='string'?error.detail:'Catálogo financeiro indisponível.');}
 return response.json();
}
export async function loadProjection(scenarios:ScenarioSet,id:string,daily:string,horizon:number,events:Contribution[]):Promise<Projection>{
 if(staticMode)return simulateScenario(scenarios,id,scenarios.version,daily,horizon,events);
 // A API aceita apenas os identificadores dos modelos fictícios; nenhum saldo observado é enviado.
 const params=new URLSearchParams({scenario_id:id,snapshot_version:scenarios.version,daily_spend:daily,horizon_days:String(horizon),contributions:JSON.stringify(events)});
 const response=await fetch(`/api/finance/project?${params}`,{cache:'no-store'});
 if(!response.ok){const error=await response.json().catch(()=>({}));throw new Error(typeof error.detail==='string'?error.detail:'Cenário indisponível.');}
 return response.json();
}
