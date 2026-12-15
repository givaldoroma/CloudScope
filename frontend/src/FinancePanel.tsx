import {useEffect,useState} from 'react';
import {money,units} from './analytics';
import {loadFinance,loadProjection,staticMode} from './data';
import {financeFilters,simulateScenario,type Finance,type FinanceFilters,type Projection,type Contribution} from './finance';
import {Icon} from './icons';

const date=(value:string|null|undefined)=>value?new Date(value.length===10?value+'T00:00:00Z':value).toLocaleDateString('pt-BR',{timeZone:'UTC'}):'Não informada';
const when=(value:string)=>new Date(value).toLocaleString('pt-BR',{timeZone:'UTC'})+' UTC';
const moneyAt=(value:string|null,currency:string|null)=>value===null?'Não informado':currency?money(value,currency):'Moeda não informada';

function BalanceChart({projection}:{projection:Projection}){
 const data=[{date:projection.inputs.reference_date,closing_balance:projection.inputs.opening_balance},...projection.daily];
 const peak=data.reduce((best,row)=>units(row.closing_balance)>units(best)?row.closing_balance:best,'0');
 const max=Number(peak)||1,x=(index:number)=>92+index/(data.length-1)*712,y=(value:string)=>156-Number(value)/max*126;
 const path=data.map((row,index)=>`${index?'L':'M'}${x(index)} ${y(row.closing_balance)}`).join(' ');
 return <div className="finance-chart"><svg viewBox="0 0 840 198" role="img" aria-label={`Saldo projetado fictício em ${projection.currency}. Consulte os valores exatos na tabela diária.`}>
  <line x1="92" x2="804" y1="30" y2="30" stroke="#e5e7ef" strokeDasharray="4 5"/><line x1="92" x2="804" y1="156" y2="156" stroke="#e5e7ef"/>
  <text x="78" y="34" textAnchor="end">{money(peak,projection.currency)}</text><text x="78" y="160" textAnchor="end">{money('0',projection.currency)}</text>
  <path d={`${path} L804 156 L92 156 Z`} fill="#7486df" opacity=".10"/><path d={path} fill="none" stroke="#7486df" strokeWidth="2.5" strokeDasharray="6 3"/>
  {data.map((row,index)=><circle key={row.date} cx={x(index)} cy={y(row.closing_balance)} r={index===0||index===data.length-1?4:2} fill="#7486df"><title>{date(row.date)}: {money(row.closing_balance,projection.currency)} · fictício</title></circle>)}
  <text x="92" y="185">{date(data[0].date)}</text><text x="804" y="185" textAnchor="end">{date(data.at(-1)!.date)}</text>
 </svg></div>;
}

export default function FinancePanel(){
 const [filters,setFilters]=useState<FinanceFilters>({...financeFilters}),[data,setData]=useState<Finance|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState(''),[refresh,setRefresh]=useState(0);
 const [scenarioId,setScenarioId]=useState('demo-usd'),[daily,setDaily]=useState('3'),[horizon,setHorizon]=useState(30),[addition,setAddition]=useState(''),[additionDate,setAdditionDate]=useState('');
 const [projection,setProjection]=useState<Projection|null>(null),[running,setRunning]=useState(false),[scenarioError,setScenarioError]=useState(''),[dayPage,setDayPage]=useState(1);
 useEffect(()=>{const controller=new AbortController();setLoading(true);setError('');
  loadFinance(filters,controller.signal).then(value=>{if(!controller.signal.aborted)setData(value);}).catch(cause=>{if(!controller.signal.aborted)setError(cause instanceof Error?cause.message:'Fonte financeira indisponível.');}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
  return()=>controller.abort();
 },[filters,refresh]);
 const change=(key:keyof FinanceFilters,value:string|number)=>setFilters(previous=>({...previous,[key]:value,page:key==='page'?Number(value):1}));
 const clearProjection=()=>{setProjection(null);setScenarioError('');setDayPage(1);};
 const selected=data?.scenarios.records.find(row=>row.id===scenarioId),meta=data?.metadata,stats=data?.summary;
 async function run(){
  if(!data)return;setScenarioError('');setRunning(true);
  try{
   if(Boolean(addition)!==Boolean(additionDate))throw new Error('Informe o valor e a data do aporte fictício, ou deixe ambos vazios.');
   const events:Contribution[]=addition?[{id:'demo-user-addition',date:additionDate,amount:addition.replace(',','.'),source_reference:'Hipótese fictícia informada na tela'}]:[];
   const normalized=daily.replace(',','.');simulateScenario(data.scenarios,scenarioId,data.scenarios.version,normalized,horizon,events);
   const result=await loadProjection(data.scenarios,scenarioId,normalized,horizon,events);
   if(result.source.kind!=='synthetic'||result.source.observed_balance_used!==false)throw new Error('O cenário deve permanecer inteiramente fictício.');
   setProjection(result);setDayPage(1);
  }catch(cause){setProjection(null);setScenarioError(cause instanceof Error?cause.message:'Não foi possível simular.');}finally{setRunning(false);}
 }
 return <section id="finance" className="inventory-page finance-page">
  <div className="page-heading"><div><div className="eyebrow"><span/> PLANEJAMENTO FINANCEIRO</div><h1>Créditos, contratos e projeções</h1><p>Valores reportados por linha e cenários com premissas explícitas.</p></div><button className="button secondary" disabled={loading} onClick={()=>setRefresh(value=>value+1)} title="Reler o catálogo local"><Icon name="refresh" size={16}/>Atualizar</button></div>
  <div className="context-line"><span><span className="online-dot"/>{staticMode||meta?.kind==='synthetic'?'Catálogo fictício de demonstração':'Catálogo OCI · dados parciais · somente leitura'}</span><span className="subtle-pill">Simulações somente fictícias</span></div>
  {meta&&<><p className="inventory-caption">Fonte: OneSubscription · coleta {when(meta.collected_at)}. Valores observados permanecem separados dos cenários.</p><p className="database-note">O catálogo pode incluir linhas históricas ou vencidas. O status da assinatura não confirma a vigência de suas linhas.</p></>}
  <section className="filter-panel" aria-label="Filtros financeiros"><div className="filter-heading"><Icon name="filter" size={17}/><strong>Catálogo observado</strong><span>Moedas e níveis sem soma automática</span><button onClick={()=>setFilters({...financeFilters})}>Limpar filtros</button></div><div className="finance-filters">
   <label>Moeda<select aria-label="Moeda do catálogo financeiro" value={filters.currency} onChange={event=>change('currency',event.target.value)}><option value="">Todas · sem conversão</option>{data?.options?.currencies.map(value=><option key={value}>{value}</option>)}</select></label>
   <label>Nível da informação<select aria-label="Nível financeiro" value={filters.record_type} onChange={event=>change('record_type',event.target.value)}><option value="">Assinaturas e linhas</option><option value="Subscription">Assinaturas</option><option value="SubscribedService">Linhas contratadas</option></select></label>
  </div></section>
  {loading&&<p className="loading-note" role="status">Consultando catálogo financeiro local…</p>}
  {error?<div className="error-panel" role="alert"><Icon name="info"/><div><strong>Catálogo indisponível</strong><p>{error}</p></div></div>:data?.status==='no_data'||data?.status==='failed'?<div className="empty-panel"><Icon name="wallet" size={32}/><h2>Sem catálogo financeiro válido</h2><p>Consulte a fonte autorizada. Falha de leitura ou saldo não informado não significa saldo zero.</p></div>:data&&<div className={loading?'is-loading':''} aria-busy={loading}>
   {data.last_attempt&&data.last_attempt.status!=='passed'&&<div className="inventory-warning" role="status">A última atualização não concluiu ({when(data.last_attempt.checked_at)}). O snapshot anterior continua identificado pela data de coleta.</div>}
   <section className="metrics" aria-label="Indicadores do catálogo financeiro">{([
    ['Assinaturas observadas',stats?.subscriptions,'No recorte selecionado'],['Linhas contratadas',stats?.services,'Resumo administrativo da assinatura'],['Linhas com saldo reportado',stats?.lines_with_reported_balance,'Valor fornecido pela fonte'],['Moedas no catálogo',data.options?.currencies.length,'Sem somar ou converter moedas'],
   ]as const).map(([title,value,caption])=><article className="metric" key={title}><div className="metric-top"><span>{title}</span><span className="metric-icon blue"><Icon name="wallet"/></span></div><strong>{value??'—'}</strong><div className="metric-detail">{caption}</div></article>)}</section>
   <section className="panel records-panel"><div className="records-heading"><div><div className="records-title"><h2>Assinaturas e linhas financeiras</h2><span className="count-badge">{data.pagination.total??'—'}</span></div><p>O total da assinatura e os valores de suas linhas representam níveis diferentes. O documento jurídico não foi verificado.</p></div></div>
    <div className="table-scroll"><table className="inventory-table finance-table"><thead><tr><th>Referência / fonte</th><th>Moeda</th><th>Vigência UTC</th><th>Total reportado</th><th>Utilizado reportado</th><th>Disponível reportado</th></tr></thead><tbody>{data.records.map(row=><tr key={row.record_id}>
     <td><strong>{row.display_name??'Referência observada'}</strong><small>{row.record_type==='Subscription'?'Assinatura':'Linha contratada'} · {row.status??'estado não informado'}</small><small className="finance-reference">{row.service_id??row.subscription_id}</small><small>{row.source}{row.pricing_model?' · '+row.pricing_model:''}</small></td>
     <td>{row.currency??'Não informada'}</td><td title={[row.time_start,row.time_end].filter(Boolean).join(' → ')}>{date(row.time_start)}<small>até {date(row.time_end)}</small></td>
     <td title={row.total_value??undefined}>{moneyAt(row.total_value,row.currency)}</td><td title={row.used_amount??undefined}>{moneyAt(row.used_amount,row.currency)}</td><td title={row.available_amount??undefined}>{moneyAt(row.available_amount,row.currency)}<small>{row.record_type==='SubscribedService'?'Escopo desta linha':'Sem saldo consolidado presumido'}</small></td>
    </tr>)}</tbody></table>{!data.records.length&&<div className="table-empty">Nenhum registro financeiro neste recorte. Isso não comprova ausência de contratos ou créditos.</div>}</div>
    <div className="table-footer"><span>Precisão preservada até 18 casas · exibição com 2 casas</span><div className="pagination"><button aria-label="Página financeira anterior" disabled={loading||data.pagination.page<=1} onClick={()=>change('page',data.pagination.page-1)}><Icon name="chevron" size={14} style={{transform:'rotate(180deg)'}}/></button><span>{data.pagination.page} / {Math.max(1,data.pagination.pages)}</span><button aria-label="Próxima página financeira" disabled={loading||data.pagination.page>=data.pagination.pages} onClick={()=>change('page',data.pagination.page+1)}><Icon name="chevron" size={14}/></button></div></div>
   </section>
  </div>}
  {data&&<section className="panel finance-simulator" aria-label="Simulador financeiro fictício"><div className="records-heading"><div><div className="eyebrow">LABORATÓRIO DE CENÁRIOS</div><h2>Simular consumo, aportes e vencimento</h2><p>Este bloco usa apenas saldos e datas fictícios. Nenhum valor observado acima entra na simulação.</p></div><span className="source-badge demo">Dados fictícios</span></div>
   <form onSubmit={event=>{event.preventDefault();void run();}}><fieldset disabled={running}><legend className="sr-only">Premissas fictícias</legend><div className="finance-scenario-fields">
    <label>Exemplo fictício<select aria-label="Cenário fictício" value={scenarioId} onChange={event=>{setScenarioId(event.target.value);clearProjection();}}>{data.scenarios.records.map(row=><option key={row.id} value={row.id}>{row.label}</option>)}</select></label>
    <label>Consumo diário fictício<input aria-label="Consumo diário fictício" inputMode="decimal" required value={daily} onChange={event=>{setDaily(event.target.value);clearProjection();}}/></label>
    <label>Horizonte<select aria-label="Horizonte da projeção" value={horizon} onChange={event=>{setHorizon(Number(event.target.value));clearProjection();}}>{[7,30,60,90,180,366].map(value=><option key={value} value={value}>{value} dias</option>)}</select></label>
    <label>Aporte fictício opcional<input aria-label="Valor do aporte fictício" inputMode="decimal" value={addition} placeholder="Sem aporte" onChange={event=>{setAddition(event.target.value);clearProjection();}}/></label>
    <label>Data do aporte UTC<input aria-label="Data do aporte fictício" type="date" value={additionDate} onChange={event=>{setAdditionDate(event.target.value);clearProjection();}}/></label>
   </div>{selected&&<p className="database-note">Saldo inicial fictício: {money(selected.opening_balance,selected.currency)} · referência {date(selected.reference_date)} · vencimento modelado no início de {date(selected.expires_on)} UTC. Todos os aportes usam esse mesmo vencimento.</p>}<button className="button primary" type="submit">{running?'Simulando…':'Simular cenário fictício'}</button></fieldset></form>
   {scenarioError&&<div className="inventory-warning" role="alert">{scenarioError}</div>}
   {!projection&&!scenarioError&&<p className="finance-scenario-note">Altere as premissas e simule. Consumo constante, aportes hipotéticos e expiração são regras do cenário; não são uma previsão oficial nem uma cobrança.</p>}
   {projection&&<div className="finance-projection"><section className="metrics" aria-label="Resultados do cenário fictício">{([
    ['Saldo final projetado',projection.summary.closing_balance],['Consumo hipotético',projection.summary.projected_consumption],['Saldo expirado no modelo',projection.summary.expired_unused],['Consumo sem saldo no modelo',projection.summary.uncovered_amount],
   ]as const).map(([title,value])=><article className="metric" key={title}><div className="metric-top"><span>{title}</span></div><strong>{money(value,projection.currency)}</strong><div className="metric-detail">Cenário fictício · {projection.currency}</div></article>)}</section>
    <h3>Saldo projetado · {projection.currency}</h3><BalanceChart projection={projection}/><p className="database-note">Primeiro saldo zero: {date(projection.summary.first_zero_balance_date)} · primeiro dia com consumo sem saldo: {date(projection.summary.first_uncovered_date)}. Expiração e consumo permanecem separados.</p>
    <div className="table-scroll"><table><thead><tr><th>Dia UTC</th><th>Aporte fictício</th><th>Consumo hipotético</th><th>Expirado</th><th>Saldo final</th></tr></thead><tbody>{projection.daily.slice((dayPage-1)*10,dayPage*10).map(row=><tr key={row.date}><td>{date(row.date)}</td><td>{money(row.contribution,projection.currency)}</td><td>{money(row.projected_consumption,projection.currency)}</td><td>{money(row.expired_unused,projection.currency)}</td><td title={row.closing_balance}>{money(row.closing_balance,projection.currency)}</td></tr>)}</tbody></table></div>
    <div className="table-footer"><span>{projection.daily.length} dias projetados · nenhuma atualização financeira real</span><div className="pagination"><button aria-label="Dias anteriores do cenário" disabled={dayPage<=1} onClick={()=>setDayPage(value=>value-1)}><Icon name="chevron" style={{transform:'rotate(180deg)'}} size={14}/></button><span>{dayPage} / {Math.ceil(projection.daily.length/10)}</span><button aria-label="Próximos dias do cenário" disabled={dayPage>=Math.ceil(projection.daily.length/10)} onClick={()=>setDayPage(value=>value+1)}><Icon name="chevron" size={14}/></button></div></div>
    <details className="finance-assumptions"><summary>Fórmulas e premissas do cenário</summary><p>Saldo final do dia = saldo inicial − saldo que expira + aporte hipotético − consumo coberto pelo saldo. Consumo sem saldo = consumo diário − consumo coberto. Os dois valores de consumo não são somados novamente.</p><ul>{projection.assumptions.map(value=><li key={value}>{value}</li>)}</ul></details>
   </div>}
  </section>}
  <details className="panel inventory-coverage finance-coverage"><summary>Fontes e limites financeiros</summary><p>ListOrganizationSubscriptions fornece o índice; ListSubscriptions fornece resumos de linhas. Saldos são valores reportados naquele escopo e data. Campos desconhecidos permanecem nulos. Não é um catálogo jurídico completo, uma fatura nem uma garantia de cobertura da tenancy.</p><p>O saldo disponível não é calculado como total menos Cost Analysis. Não há soma entre assinatura e linha, conversão de moedas, renovação automática ou incorporação de cenários aos dados observados. A validação financeira CSV continua independente.</p><p>As simulações desta etapa são inteiramente fictícias, conforme a opção do responsável. Atualizar apenas relê o catálogo local.</p>
   {meta&&<div className="table-scroll"><table><thead><tr><th>Operação</th><th>Região</th><th>Consultas</th><th>Resultado</th></tr></thead><tbody>{(data?.last_attempt?.operations??meta.operations).map((op,index)=><tr key={index}><td>{op.operation}</td><td>{op.region}</td><td>{op.calls}</td><td>{op.status==='passed'?'Concluída':`${op.http_status??''} ${op.code??'Indisponível'}`}</td></tr>)}</tbody></table></div>}
  </details>
 </section>;
}
