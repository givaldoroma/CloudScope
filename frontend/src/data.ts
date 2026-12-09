import { filterStatic } from './analytics';
import type { CostRecord, Dashboard, Filters } from './types';
import { filterInventory, type Inventory, type InventoryFilters } from './inventory';
import { filterDatabases, type Databases, type DatabaseFilters } from './databases';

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
