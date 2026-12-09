import {unavailableRegion,type RegionalCoverageRow} from './regional.js';
import type { InventoryOperation } from './inventory.js';

export type DatabaseRecord = {
  resource_id: string; resource_type: 'Database' | 'PluggableDatabase' | 'AutonomousDatabase' | 'AutonomousContainerDatabase';
  display_name: string | null; region: string; compartment_id: string; compartment_name: string | null;
  state: string | null; time_created: string | null; db_name: string | null; db_unique_name: string | null;
  db_version: string | null; patch_version: string | null; is_cdb: boolean | null;
  parent_id: string | null; parent_name: string | null; parent_detail_status: string | null;
  db_home_id: string | null; db_system_id: string | null; vm_cluster_id: string | null; open_mode: string | null;
  detail_status: 'passed' | 'failed'; home_status: string; pdb_list_status: string; pdb_count: number | null;
  listed_in_parent: boolean | null; source: string; discovery: string; classification: string;observed_at?:string|null;
};
export type Databases = {
  status: 'available' | 'empty_index' | 'no_matches' | 'failed' | 'no_data';
  metadata: null | { kind: 'partial' | 'synthetic'; profile: string; collected_at: string; regions: string[];
    version: string; complete_tenancy: false; sql_used: false; source: string; operations: InventoryOperation[]; detail_failures: number;regional_mode?:boolean;regional_coverage?:RegionalCoverageRow[];snapshot_updated_at?:string;collected_until?:string; };
  last_attempt: null | { status: string; checked_at: string; regions: string[]; operations: InventoryOperation[];regional_mode?:boolean;regional_coverage?:RegionalCoverageRow[] };
  summary: null | { observed: number; verified: number; databases: number; cdbs: number; pdbs: number; classification_unknown: number; pdbs_verified: number };
  options: null | { regions: string[]; classifications: string[]; states: string[]; compartments: { id: string; name: string | null }[]; containers: { id: string; name: string | null }[] };
  records: DatabaseRecord[]; pagination: { page: number; page_size: number; total: number | null; pages: number };
};
export type DatabaseFilters = { classification: string;observed_at?:string|null; region: string; compartment: string; container: string; state: string; detail_status: string; q: string; page: number; page_size: number };
export const databaseFilters: DatabaseFilters = { classification: '', region: '', compartment: '', container: '', state: '', detail_status: '', q: '', page: 1, page_size: 10 };
export const classificationName = (value: string) => ({ CDB: 'CDB', PDB: 'PDB', AUTONOMOUS: 'Banco autônomo', NON_CDB: 'Banco não CDB', UNKNOWN: 'Classificação não confirmada' }[value] ?? value);
export const databaseTypeName = (value: string) => ({ Database: 'Oracle Database', PluggableDatabase: 'Pluggable Database', AutonomousDatabase: 'Autonomous Database', AutonomousContainerDatabase: 'CDB autônomo' }[value] ?? value);

export function filterDatabases(source: Databases, filters: DatabaseFilters): Databases {
  if (source.metadata?.kind !== 'synthetic') throw new Error('A demonstração de bancos aceita somente dados fictícios.');
  if (!Number.isInteger(filters.page) || !Number.isInteger(filters.page_size) || filters.page < 1 || filters.page_size < 1 || filters.page_size > 100) throw new Error('Paginação inválida.');
  const missing=unavailableRegion(source.metadata.regional_coverage,filters.region);
  if(missing)return {...source,status:['pending','not_queried'].includes(missing.status)?'no_data':'failed',summary:null,records:[],pagination:{page:1,page_size:filters.page_size,total:null,pages:0}};
  const query = filters.q.trim().toLocaleLowerCase();
  const rows = source.records.filter(row => (!filters.classification || row.classification === filters.classification)
    && (!filters.region || row.region === filters.region) && (!filters.compartment || row.compartment_id === filters.compartment)
    && (!filters.container || row.resource_id === filters.container || row.parent_id === filters.container)
    && (!filters.detail_status || row.detail_status === filters.detail_status)
    && (!filters.state || row.state === filters.state) && (!query || [row.resource_id, row.display_name, row.db_name, row.db_unique_name, row.compartment_name, row.db_version, row.patch_version].join(' ').toLocaleLowerCase().includes(query)))
    .sort((a,b) => (a.display_name ?? '').localeCompare(b.display_name ?? '') || a.region.localeCompare(b.region) || a.resource_id.localeCompare(b.resource_id));
  const pages = Math.ceil(rows.length / filters.page_size), page = Math.min(filters.page, Math.max(pages, 1));
  return { ...source, status: rows.length ? 'available' : source.metadata.regional_coverage?.find(row=>row.region===filters.region)?.status==='empty'?'empty_index':'no_matches', summary: {
    observed: rows.length, verified: rows.filter(row => row.detail_status === 'passed').length,
    databases: rows.filter(row => row.resource_type !== 'PluggableDatabase').length, cdbs: rows.filter(row => row.is_cdb === true).length,
    pdbs: rows.filter(row => row.resource_type === 'PluggableDatabase').length,
    pdbs_verified: rows.filter(row => row.resource_type === 'PluggableDatabase' && row.detail_status === 'passed').length,
    classification_unknown: rows.filter(row => row.resource_type === 'Database' && row.is_cdb === null).length },
    records: rows.slice((page-1)*filters.page_size,page*filters.page_size), pagination: { page, page_size: filters.page_size, total: rows.length, pages } };
}
