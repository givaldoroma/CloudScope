import {units} from './analytics.js';
import type {InventoryOperation} from './inventory.js';
export type FinanceRecord={record_id:string;record_type:'Subscription'|'SubscribedService';subscription_id:string;service_id:string|null;display_name:string|null;currency:string|null;status:string|null;pricing_model:string|null;time_start:string|null;time_end:string|null;total_value:string|null;used_amount:string|null;available_amount:string|null;funded_allocation_value:string|null;source:string;detail_status:string;contract_id:null};
export type Contribution={id:string;date:string;amount:string;source_reference:string};
export type ScenarioTemplate={id:string;label:string;currency:string;reference_date:string;opening_balance:string;expires_on:string|null};
export type ScenarioSet={kind:'synthetic';version:string;records:ScenarioTemplate[]};
export type Finance={status:string;metadata:null|{kind:'partial'|'synthetic';profile:string;source_type:string;collected_at:string;version:string;region:string;operations:InventoryOperation[];legal_document_verified:false;balance_scope:string;costs_deducted_automatically:false};last_attempt:null|{status:string;checked_at:string;operations:InventoryOperation[]};options:null|{currencies:string[];types:string[]};summary:null|{observed:number;subscriptions:number;services:number;lines_with_reported_balance:number};records:FinanceRecord[];scenarios:ScenarioSet;pagination:{page:number;page_size:number;total:number|null;pages:number}};
export type FinanceFilters={currency:string;record_type:string;page:number;page_size:number};
export const financeFilters:FinanceFilters={currency:'',record_type:'',page:1,page_size:10};
export type ProjectionRow={date:string;opening_balance:string;contribution:string;expired_unused:string;projected_consumption:string;deducted_from_balance:string;uncovered_amount:string;closing_balance:string};
export type Projection={kind:'projected';currency:string;inputs:{currency:string;reference_date:string;opening_balance:string;expires_on:string|null;daily_spend:string;horizon_days:number;contributions:Contribution[]};summary:{closing_balance:string;planned_contributions:string;projected_consumption:string;expired_unused:string;uncovered_amount:string;first_zero_balance_date:string|null;zero_balance_reason:string|null;first_uncovered_date:string|null};daily:ProjectionRow[];assumptions:string[];source:{kind:'synthetic';reference:string;version:string;observed_balance_used:false}};
export const scenarioAssumptions=[
 'Consumo diário constante informado pelo usuário; não é uma previsão oficial da Oracle.',
 'O dia da referência não é projetado; o primeiro consumo ocorre no dia UTC seguinte.',
 'Aportes são hipóteses e entram no início do dia; não comprovam créditos adquiridos.',
 'No modelo diário, todo saldo remanescente expira no início da data expires_on, se informada.',
 'Não há renovação, câmbio, impostos, preços futuros ou novas elegibilidades presumidos.',
 'Valor sem cobertura é consumo do cenário sem saldo neste modelo; não é uma fatura nem cobrança confirmada.',
];
const SCALE=1000000000000000000n;
function amount(value:string):bigint {const result=units(value);if(value.length>100||result<0n||result>=100000000000000000000n*SCALE)throw new Error('Valor do cenário inválido.');return result;}
const exact=(value:bigint)=>`${value/SCALE}.${(value%SCALE).toString().padStart(18,'0')}`;
function iso(value:string):number {const time=Date.parse(value+'T00:00:00Z');if(!/^\d{4}-\d{2}-\d{2}$/.test(value)||!Number.isFinite(time)||new Date(time).toISOString().slice(0,10)!==value)throw new Error('Data do cenário inválida.');return time;}

export function filterFinance(source:Finance,filters:FinanceFilters):Finance{
 if(source.metadata?.kind!=='synthetic')throw new Error('A demonstração financeira aceita somente dados fictícios.');
 if(!Number.isInteger(filters.page)||filters.page<1||!Number.isInteger(filters.page_size)||filters.page_size<1||filters.page_size>100)throw new Error('Paginação financeira inválida.');
 const rows=source.records.filter(row=>(!filters.currency||row.currency===filters.currency)&&(!filters.record_type||row.record_type===filters.record_type)).sort((a,b)=>a.record_id.localeCompare(b.record_id));
 const pages=Math.ceil(rows.length/filters.page_size),page=Math.min(filters.page,Math.max(1,pages));
 return {...source,status:rows.length?'available':'no_matches',summary:{observed:rows.length,subscriptions:new Set(rows.map(row=>row.subscription_id)).size,services:rows.filter(row=>row.record_type==='SubscribedService').length,lines_with_reported_balance:rows.filter(row=>row.record_type==='SubscribedService'&&row.available_amount!==null).length},records:rows.slice((page-1)*filters.page_size,page*filters.page_size),pagination:{page,page_size:filters.page_size,total:rows.length,pages}};
}

export function simulateScenario(source:ScenarioSet,id:string,version:string,daily:string,horizon:number,events:Contribution[]=[]):Projection{
 const template=source.records.find(row=>row.id===id);
 if(source.kind!=='synthetic'||!template||source.version!==version)throw new Error('Cenário fictício desconhecido ou desatualizado.');
 if(!Number.isInteger(horizon)||horizon<1||horizon>366||!Array.isArray(events)||events.length>100)throw new Error('Horizonte ou aportes inválidos.');
 const start=iso(template.reference_date),expiry=template.expires_on?iso(template.expires_on):null,end=start+horizon*86400000;
 let balance=amount(template.opening_balance);const rate=amount(daily),ids=new Set<string>(),additions=new Map<number,bigint>();
 for(const event of events){
  if(Object.keys(event).sort().join(',')!=='amount,date,id,source_reference'||typeof event.id!=='string'||!event.id||event.id.length>100||ids.has(event.id)||typeof event.source_reference!=='string'||!event.source_reference.trim()||event.source_reference.length>500)throw new Error('Referência ou identificador do aporte inválido.');
  ids.add(event.id);const when=iso(event.date),value=amount(event.amount);
  if(when<=start||when>end||expiry!==null&&when>=expiry)throw new Error('Aporte fora do horizonte ou após o vencimento modelado.');
  additions.set(when,(additions.get(when)??0n)+value);
 }
 let expired=0n,uncovered=0n,consumption=0n,contributions=0n,firstUncovered:string|null=null,zeroDate:string|null=balance===0n?template.reference_date:null,zeroReason:string|null=balance===0n?'initial_zero':null;
 const rows:ProjectionRow[]=[];
 for(let offset=1;offset<=horizon;offset++){
  const current=start+offset*86400000,date=new Date(current).toISOString().slice(0,10),opening=balance,forfeited=expiry!==null&&current>=expiry?balance:0n;
  balance-=forfeited;const addition=additions.get(current)??0n;balance+=addition;
  const deducted=balance<rate?balance:rate,shortfall=rate-deducted;balance-=deducted;
  expired+=forfeited;uncovered+=shortfall;consumption+=rate;contributions+=addition;
  if(shortfall>0n&&firstUncovered===null)firstUncovered=date;
  if(balance===0n&&zeroDate===null){zeroDate=date;zeroReason=forfeited>0n?'expiry':'consumption';}
  rows.push({date,opening_balance:exact(opening),contribution:exact(addition),expired_unused:exact(forfeited),projected_consumption:exact(rate),deducted_from_balance:exact(deducted),uncovered_amount:exact(shortfall),closing_balance:exact(balance)});
 }
 return {kind:'projected',currency:template.currency,inputs:{currency:template.currency,reference_date:template.reference_date,opening_balance:template.opening_balance,expires_on:template.expires_on,daily_spend:daily,horizon_days:horizon,contributions:events},summary:{closing_balance:exact(balance),planned_contributions:exact(contributions),projected_consumption:exact(consumption),expired_unused:exact(expired),uncovered_amount:exact(uncovered),first_zero_balance_date:zeroDate,zero_balance_reason:zeroReason,first_uncovered_date:firstUncovered},daily:rows,assumptions:scenarioAssumptions,source:{kind:'synthetic',reference:id,version:source.version,observed_balance_used:false}};
}
