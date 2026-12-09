import {unavailableRegion,type RegionalCoverageRow} from './regional.js';
export type InventoryRecord = {
  resource_id: string; resource_type: 'Instance' | 'Volume' | 'BootVolume'; display_name: string | null;
  region: string; compartment_id: string; compartment_name: string | null; state: string | null;
  availability_domain: string | null; time_created: string | null; shape: string | null;
  ocpus: string | null; memory_gbs: string | null; size_gbs: number | null;
  detail_status: 'passed' | 'failed'; source: string;observed_at?:string|null;
};
export type InventoryOperation = { operation: string; region: string; status: string; calls: number;
  returned: number; code?: string | null; http_status?: number | null };
export type Inventory = {
  status: 'available' | 'empty_index' | 'no_matches' | 'failed' | 'no_data';
  metadata: null | { kind: 'partial' | 'synthetic'; profile: string; collected_at: string;
    version: string; regions: string[]; source: string; complete_tenancy: false;
    detail_failures: number; operations: InventoryOperation[];regional_mode?:boolean;regional_coverage?:RegionalCoverageRow[];snapshot_updated_at?:string;collected_until?:string; };
  last_attempt: null | { status: string; checked_at: string; regions: string[]; operations: InventoryOperation[];regional_mode?:boolean;regional_coverage?:RegionalCoverageRow[] };
  summary: null | { observed: number; verified: number; instances: number; volumes: number };
  options: null | { regions: string[]; types: string[]; states: string[]; compartments: { id: string; name: string | null }[] };
  records: InventoryRecord[]; pagination: { page: number; page_size: number; total: number | null; pages: number };
};
export type InventoryFilters = { resource_type: string; region: string; compartment: string; state: string; q: string; page: number; page_size: number };
export const inventoryFilters: InventoryFilters = { resource_type: '', region: '', compartment: '', state: '', q: '', page: 1, page_size: 20 };
export const typeName = (kind: string) => ({ Instance: 'Compute', Volume: 'Volume de bloco', BootVolume: 'Volume de boot' }[kind] ?? kind);

export function filterInventory(source: Inventory, filters: InventoryFilters): Inventory {
  if (source.metadata?.kind !== 'synthetic') throw new Error('A demonstração de inventário aceita somente recursos fictícios.');
  if (filters.page < 1 || filters.page_size < 1 || filters.page_size > 100) throw new Error('Paginação inválida.');
  const missing=unavailableRegion(source.metadata.regional_coverage,filters.region);
  if(missing)return {...source,status:['pending','not_queried'].includes(missing.status)?'no_data':'failed',summary:null,records:[],pagination:{page:1,page_size:filters.page_size,total:null,pages:0}};
  const query = filters.q.trim().toLocaleLowerCase();
  const rows = source.records.filter(row => (!filters.resource_type || row.resource_type === filters.resource_type)
    && (!filters.region || row.region === filters.region) && (!filters.compartment || row.compartment_id === filters.compartment)
    && (!filters.state || row.state === filters.state) && (!query || [row.resource_id, row.display_name, row.compartment_name, row.shape].join(' ').toLocaleLowerCase().includes(query)))
    .sort((a, b) => (a.display_name ?? '').localeCompare(b.display_name ?? '') || a.region.localeCompare(b.region) || a.resource_id.localeCompare(b.resource_id));
  const pages = Math.ceil(rows.length / filters.page_size), page = Math.min(filters.page, Math.max(pages, 1));
  return { ...source, status: rows.length ? 'available' : source.metadata.regional_coverage?.find(row=>row.region===filters.region)?.status==='empty'?'empty_index':'no_matches', summary: { observed: rows.length,
    verified: rows.filter(row => row.detail_status === 'passed').length,
    instances: rows.filter(row => row.resource_type === 'Instance').length,
    volumes: rows.filter(row => row.resource_type !== 'Instance').length },
    records: rows.slice((page - 1) * filters.page_size, page * filters.page_size),
    pagination: { page, page_size: filters.page_size, total: rows.length, pages } };
}
