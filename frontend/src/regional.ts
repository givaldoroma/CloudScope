export type RegionalCoverageRow = {
  region:string;status:'data'|'empty'|'partial'|'retained'|'denied'|'failed'|'not_queried'|'pending';
  snapshot_available:boolean;rows:number|null;verified:number|null;collected_at:string|null;
  attempted_at:string|null;last_attempt_status:string|null;last_attempt_denied:boolean;
  errors:{operation:string;http_status:number|null;code:string|null}[];
};
export const regionalStatus=(value:string)=>({data:'Consultado com dados',empty:'Consulta vazia',partial:'Detalhes pendentes',retained:'Snapshot anterior',denied:'Acesso negado',failed:'Consulta indisponível',not_queried:'Não consultado',pending:'Em andamento'}[value]??value);
export const unavailableRegion=(rows:RegionalCoverageRow[]|undefined,region:string)=>rows?.find(row=>row.region===region&&!row.snapshot_available);
