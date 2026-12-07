import { filterStatic } from './analytics';
import type { CostRecord, Dashboard, Filters } from './types';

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
