import type {InventoryOperation} from './inventory.js';
import {unavailableRegion,type RegionalCoverageRow} from './regional.js';
export type BackupItem={backup_id:string;database_id:string;display_name:string|null;backup_type:string|null;state:string|null;time_started:string|null;time_ended:string|null;retention_days:number|null;available_until:string|null;is_automatic:boolean|null;is_restorable:boolean|null};
export type ProtectionRecord={resource_id:string;resource_type:string;display_name:string|null;region:string;compartment_id:string;compartment_name:string|null;parent_id:string|null;parent_name?:string|null;
 inventory_state:string|null;inventory_detail_status:string;inventory_observed_at:string;evaluation_basis:string;auto_backup_enabled:boolean|null;
 recovery_window_days:number|null;adb_retention_days:number|null;long_term_retention_days:number|null;long_term_disabled:boolean|null;backup_window:string|null;full_backup_window:string|null;full_backup_day:string|null;destination_types:string;
 policy_id:string|null;policy_name:string|null;policy_state:string|null;policy_status:string;policy_retention_days:number|null;retention_lock:boolean|null;config_status:string;history_status:string;history_count:number|null;
 latest_backup_state:string|null;latest_backup_started:string|null;latest_backup_ended:string|null;latest_active_ended:string|null;failed_backup_count:number|null;service_last_backup_at:string|null;service_last_failed_at:string|null;
 detail_status:string;source:string;restore_tested:false;observed_at?:string|null;backups?:BackupItem[]|null};
export type Protection={status:string;metadata:null|{kind:'partial'|'synthetic';profile:string;collected_at:string;regions:string[];version:string;operations:InventoryOperation[];restore_tested:false;rpo_target:null;retention_target:null;history_scope:string;regional_mode?:boolean;regional_coverage?:RegionalCoverageRow[];snapshot_updated_at?:string};
 last_attempt:null|{status:string;checked_at:string;operations:InventoryOperation[];regional_coverage?:RegionalCoverageRow[]};summary:null|{observed:number;evaluated_databases:number;automatic_enabled:number;with_active_backup:number;query_gaps:number;inherited_pdbs:number};
 options:null|{regions:string[];types:string[];bases:string[];states:string[];compartments:{id:string;name:string|null}[]};records:ProtectionRecord[];pagination:{page:number;page_size:number;total:number|null;pages:number}};
export type ProtectionFilters={resource_type:string;region:string;basis:string;auto:string;state:string;q:string;page:number;page_size:number};
export const protectionFilters:ProtectionFilters={resource_type:'',region:'',basis:'',auto:'',state:'',q:'',page:1,page_size:10};
export const basisName=(value:string)=>({direct:'Consulta direta',inherited:'Referência do CDB',parent_unknown:'Pai não confirmado',container_context:'Configuração do contêiner'}[value]??value);
export const autoName=(value:boolean|null)=>value===true?'Ativado na configuração':value===false?'Desativado na configuração':'Não informado pela API';
export function filterProtection(source:Protection,filters:ProtectionFilters):Protection {
 if(!Number.isInteger(filters.page)||filters.page<1||!Number.isInteger(filters.page_size)||filters.page_size<1||filters.page_size>100)throw new Error('Paginação de proteção inválida.');
 if(source.metadata?.kind!=='synthetic')throw new Error('A demonstração de proteção aceita somente dados fictícios.');
 const missing=unavailableRegion(source.metadata.regional_coverage,filters.region);
 if(missing)return {...source,status:['not_queried','pending'].includes(missing.status)?'no_data':'failed',summary:null,records:[],pagination:{page:1,page_size:filters.page_size,total:null,pages:0}};
 const query=filters.q.trim().toLocaleLowerCase();
 const rows=source.records.filter(row=>(!filters.region||row.region===filters.region)&&(!filters.state||row.inventory_state===filters.state)&&(!filters.resource_type||row.resource_type===filters.resource_type)&&(!filters.basis||row.evaluation_basis===filters.basis)&&(!filters.auto||(filters.auto==='unknown'?row.auto_backup_enabled===null:row.auto_backup_enabled===(filters.auto==='enabled')))&&(!query||[row.display_name,row.resource_id,row.compartment_name,row.policy_name].join(' ').toLocaleLowerCase().includes(query)))
  .sort((a,b)=>(a.display_name??'').localeCompare(b.display_name??'')||a.region.localeCompare(b.region)||a.resource_id.localeCompare(b.resource_id));
 const pages=Math.ceil(rows.length/filters.page_size),page=Math.min(filters.page,Math.max(1,pages));
 return {...source,status:rows.length?'available':'no_matches',summary:{observed:rows.length,evaluated_databases:rows.filter(row=>row.evaluation_basis==='direct'&&row.config_status==='passed'&&row.history_status==='passed').length,
  automatic_enabled:rows.filter(row=>row.evaluation_basis==='direct'&&row.auto_backup_enabled===true).length,with_active_backup:rows.filter(row=>row.evaluation_basis==='direct'&&row.latest_active_ended!==null).length,
  query_gaps:rows.filter(row=>row.detail_status==='failed'||row.policy_status==='failed').length,inherited_pdbs:rows.filter(row=>row.evaluation_basis==='inherited').length},records:rows.slice((page-1)*filters.page_size,page*filters.page_size),pagination:{page,page_size:filters.page_size,total:rows.length,pages}};
}
