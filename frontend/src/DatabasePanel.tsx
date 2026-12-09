import { useEffect, useRef, useState } from 'react';
import { loadDatabases, staticMode } from './data';
import { classificationName, databaseFilters, databaseTypeName, type DatabaseFilters, type DatabaseRecord, type Databases } from './databases';
import { Icon } from './icons';

const dateTime = (value: string) => new Date(value).toLocaleString('pt-BR', {timeZone:'UTC'}) + ' UTC';
const queryStatus = (value: string) => ({passed:'Concluída',failed:'Não confirmada',not_applicable:'Não se aplica a este tipo',not_queried:'Não consultada',not_reported:'Não informado pela API'}[value] ?? value);

export default function DatabasePanel() {
  const [filters,setFilters] = useState<DatabaseFilters>({...databaseFilters});
  const [data,setData] = useState<Databases | null>(null);
  const [loading,setLoading] = useState(true), [error,setError] = useState(''), [refresh,setRefresh] = useState(0);
  const [detail,setDetail] = useState<DatabaseRecord | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    const timer = window.setTimeout(() => {
      loadDatabases(filters,controller.signal).then(response => {if (!controller.signal.aborted) setData(response);})
        .catch(cause => {if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Consulta indisponível.');})
        .finally(() => {if (!controller.signal.aborted) setLoading(false);});
    },180);
    return () => {window.clearTimeout(timer);controller.abort();};
  },[filters,refresh]);
  useEffect(() => {if (detail) dialog.current?.showModal();else dialog.current?.close();},[detail]);
  const change = (key:keyof DatabaseFilters,value:string|number) => setFilters(previous => ({...previous,[key]:value,page:key==='page'?Number(value):1}));
  const scopeTo = (identifier:string) => {setDetail(null);setFilters({...databaseFilters,container:identifier});};
  const metadata=data?.metadata, summary=data?.summary, fictional=staticMode||metadata?.kind==='synthetic';
  return <section id="databases" className="inventory-page database-page">
    <div className="page-heading"><div><div className="eyebrow"><span /> METADADOS DE BANCOS</div><h1>Bancos, CDBs e PDBs</h1><p>Vínculos e estados informados pelas APIs da OCI.</p></div><button className="button secondary" disabled={loading} onClick={()=>setRefresh(value=>value+1)} title="Reler o snapshot local"><Icon name="refresh" size={16}/>Atualizar</button></div>
    <div className="context-line"><span><span className="online-dot"/>{fictional?'Demonstração · bancos inteiramente fictícios':'Plano de controle OCI · sem conexão SQL'}</span><span className="subtle-pill">Cobertura parcial</span></div>
    {metadata&&<p className="inventory-caption">Coleta: {dateTime(metadata.collected_at)} <span>·</span> Regiões: {metadata.regions.join(', ')}</p>}
    <section className="filter-panel" aria-label="Filtros de bancos"><div className="filter-heading"><Icon name="filter" size={17}/><strong>Seu recorte de bancos</strong><span>Vínculos preservados pela fonte</span><button onClick={()=>setFilters({...databaseFilters})}>Limpar filtros</button></div><div className="database-filters">
      <label>Classificação<select aria-label="Classificação do banco" value={filters.classification} onChange={e=>change('classification',e.target.value)}><option value="">Todas as classificações</option>{data?.options?.classifications.map(value=><option key={value} value={value}>{classificationName(value)}</option>)}</select></label>
      <label>CDB / contêiner<select aria-label="CDB ou contêiner" value={filters.container} onChange={e=>change('container',e.target.value)}><option value="">Todos os vínculos</option>{data?.options?.containers.map(value=><option key={value.id} value={value.id}>{value.name??value.id}</option>)}</select></label>
      <label>Região<select aria-label="Região dos bancos" value={filters.region} onChange={e=>change('region',e.target.value)}><option value="">Todas as consultadas</option>{data?.options?.regions.map(value=><option key={value}>{value}</option>)}</select></label>
      <label>Compartimento<select aria-label="Compartimento dos bancos" value={filters.compartment} onChange={e=>change('compartment',e.target.value)}><option value="">Todos os retornados</option>{data?.options?.compartments.map(value=><option key={value.id} value={value.id}>{value.name??value.id}</option>)}</select></label>
      <label>Estado OCI<select aria-label="Estado OCI do banco" value={filters.state} onChange={e=>change('state',e.target.value)}><option value="">Todos os estados</option>{data?.options?.states.map(value=><option key={value}>{value}</option>)}</select></label>
    </div></section>
    {loading&&<p className="loading-note" role="status">Consultando os metadados locais…</p>}
    {error?<div className="error-panel" role="alert"><Icon name="info"/><div><strong>Não foi possível exibir os bancos</strong><p>{error}</p><button onClick={()=>setRefresh(value=>value+1)}>Tentar novamente</button></div></div>
      :data?.status==='no_data'||data?.status==='failed'?<div className="empty-panel"><Icon name="database" size={36}/><h2>{data.status==='failed'?'Consulta de bancos não concluída':'Nenhuma coleta de bancos'}</h2><p>Confira o roteiro de coleta e os acessos abaixo. A falta de dados não comprova ausência de bancos ou PDBs.</p></div>
      :data&&<div className={loading?'is-loading':''} aria-busy={loading}>
        {data.last_attempt&&data.last_attempt.status!=='passed'&&<div className="inventory-warning" role="status"><Icon name="info" size={18}/><span>A última atualização não foi concluída. A visão mantém o snapshot anterior de {metadata?dateTime(metadata.collected_at):'data não informada'}.</span></div>}
        {!!metadata?.detail_failures&&<div className="inventory-warning" role="status"><Icon name="info" size={18}/><span>{fictional?'O exemplo inclui':'A coleta contém'} {metadata.detail_failures} registro(s) com detalhe não confirmado. Os dados do índice/listagem permanecem identificados; falha de consulta não prova exclusão.</span><button className="database-parent" onClick={()=>setFilters({...databaseFilters,detail_status:'failed'})}>Ver não confirmados</button></div>}
        {filters.detail_status==='failed'&&<p className="database-note">Filtro ativo: detalhes não confirmados. <button className="database-parent" onClick={()=>setFilters({...databaseFilters})}>Mostrar todos</button></p>}
        <section className="metrics database-metrics" aria-label="Indicadores de bancos">{([
          ['Bancos / contêineres',summary?.databases,'Exclui os registros PDB','database'],
          ['CDBs confirmados',summary?.cdbs,'Classificação explícita da fonte','rows'],
          ['PDBs observados',summary?.pdbs,`${summary?.pdbs_verified??'—'} com detalhe confirmado`,'grid'],
          ['Detalhes confirmados',summary?.verified,`${summary?.observed??'—'} registros no recorte`,'shield'],
        ] as const).map(([title,value,caption,icon])=><article className="metric" key={title}><div className="metric-top"><span>{title}</span><span className="metric-icon purple"><Icon name={icon}/></span></div><strong>{value?.toLocaleString('pt-BR')??'—'}</strong><div className="metric-detail">{caption}</div></article>)}</section>
        <p className="database-note">CDBs estão incluídos no indicador de bancos/contêineres. Estado OCI e modo de abertura são metadados distintos; não há verificação SQL nesta visão.</p>
        <section className="panel records-panel"><div className="records-heading"><div><div className="records-title"><h2>Bancos e vínculos observados</h2><span className="count-badge">{data.pagination.total??'—'}</span></div><p>Origem, classificação e relacionamento em uma única coleta.</p></div><label className="search-field"><Icon name="search" size={17}/><input type="search" aria-label="Buscar bancos" placeholder="Buscar banco, PDB, versão…" value={filters.q} onChange={e=>change('q',e.target.value)}/></label></div>
          <div className="table-scroll"><table className="inventory-table database-table"><thead><tr><th>Banco / PDB</th><th>Classificação</th><th>Estado OCI / abertura</th><th>CDB / contêiner</th><th>Versão / patch</th><th>Detalhes</th></tr></thead><tbody>{data.records.map(row=><tr key={`${row.region}-${row.resource_id}`}>
            <td><button className="inventory-name" onClick={()=>setDetail(row)}>{row.display_name??row.db_name??row.resource_id}</button><small>{row.db_unique_name??databaseTypeName(row.resource_type)}</small><small>{row.detail_status==='passed'?'Detalhe confirmado':row.source==='OCI_PDB_LIST'?'Somente listagem OCI':'Somente índice de busca'}</small></td>
            <td><span className={`database-class ${row.classification==='UNKNOWN'?'unknown':''}`}>{classificationName(row.classification)}</span><small>{row.compartment_name??row.compartment_id}</small></td>
            <td><span className="inventory-state">{row.state??'Não informado'}</span><small>{row.open_mode??'Abertura não informada'}</small></td>
            <td>{row.parent_id?<button className="database-parent" onClick={()=>scopeTo(row.parent_id!)} title="Ver este contêiner e seus vínculos">{row.parent_name??'Contêiner fora da coleta'}</button>:row.is_cdb===true?<button className="database-parent" onClick={()=>scopeTo(row.resource_id)}>Ver vínculos deste CDB</button>:<span className="muted">{row.resource_type==='PluggableDatabase'?'Vínculo não confirmado':row.resource_type==='AutonomousDatabase'?'Não informado pela API':'Não informado / não se aplica'}</span>}<small>{row.resource_type==='Database'?(row.pdb_count==null?'Listagem PDB não disponível':`${row.pdb_count} PDB(s) na listagem OCI`):row.region}</small></td>
            <td>{row.db_version??row.patch_version??'Não informada'}<small>{row.db_version&&row.resource_type==='Database'?'Database Home':row.patch_version?'Patch informado pela API':''}</small></td><td><button className="row-detail" aria-label={`Detalhes do banco ${row.display_name??row.resource_id}`} onClick={()=>setDetail(row)}><Icon name="chevron" size={15}/></button></td>
          </tr>)}</tbody></table>{!data.records.length&&<div className="table-empty">{data.status==='empty_index'?'A busca não retornou bancos acessíveis neste escopo. Isso não comprova ausência na conta.':'Nenhum registro corresponde ao recorte.'}</div>}</div>
          <div className="table-footer"><span>{data.pagination.total??0} registros no recorte</span><div className="pagination"><button aria-label="Página anterior de bancos" disabled={loading||data.pagination.page<=1} onClick={()=>change('page',data.pagination.page-1)}><Icon name="chevron" size={14} style={{transform:'rotate(180deg)'}}/></button><span>{data.pagination.page} / {Math.max(1,data.pagination.pages)}</span><button aria-label="Próxima página de bancos" disabled={loading||data.pagination.page>=data.pagination.pages} onClick={()=>change('page',data.pagination.page+1)}><Icon name="chevron" size={14}/></button></div></div>
        </section>
      </div>}
    <details className="panel inventory-coverage database-coverage"><summary>Fontes, vínculos e acessos de bancos</summary><p>{fictional?'No exemplo, recursos e consultas são simulados. ':''}A descoberta usa o índice OCI Search e as APIs de Database. PDBs também são listados por banco e deduplicados pelo identificador. A classificação CDB depende de informação explícita da API; ausência dessa informação permanece desconhecida.</p><p>O plano de controle pode ter atraso. Bancos externos, objetos não registrados e PDBs fora da visibilidade das APIs não são comprovados por esta coleta. Autônomos são tipos próprios; um vínculo CDB ausente não é preenchido por suposição.</p><p>São preservados apenas metadados de inventário. Senhas, carteiras, strings de conexão e dados de aplicação não são armazenados nem exibidos. Nenhuma consulta SQL é executada nos bancos Oracle.</p>{!metadata&&!data?.last_attempt?<p>Nenhuma consulta de bancos registrada nesta base.</p>:<div className="table-scroll"><table><thead><tr><th>Operação</th><th>Região</th><th>Consultas registradas</th><th>Resultado</th></tr></thead><tbody>{(data?.last_attempt?.operations??metadata?.operations??[]).map((op,index)=><tr key={index}><td>{op.operation}</td><td>{op.region}</td><td>{op.calls}</td><td>{fictional?'Simulado · ':''}{op.status==='passed'?'Concluída':`${op.http_status??'Sem status HTTP'} ${op.code??'Indisponível'}`}</td></tr>)}</tbody></table></div>}</details>
    <dialog ref={dialog} className="detail-dialog" onCancel={()=>setDetail(null)} onClick={event=>{if(event.target===dialog.current)setDetail(null);}}><div className="dialog-top"><span className="dialog-icon"><Icon name="database" size={25}/></span><button className="icon-button" aria-label="Fechar detalhes do banco" onClick={()=>setDetail(null)}><Icon name="close"/></button></div>{detail&&<><div className="eyebrow">METADADO DE BANCO</div><h2>{detail.display_name??detail.db_name??'Banco observado'}</h2><dl>{([
      ['Tipo OCI',databaseTypeName(detail.resource_type)],['Classificação',classificationName(detail.classification)],['Identificador',detail.resource_id],
      ['Nome do banco / PDB',detail.db_name??'Não confirmado'],['DB unique name',detail.db_unique_name??'Não informado'],['Estado OCI',detail.state??'Não informado'],['Modo de abertura (API)',detail.open_mode??'Não informado; sem consulta SQL'],
      ['Versão do banco / DB Home',detail.db_version??'Não informada'],['Patch informado',detail.patch_version??'Não informado'],['Consulta ao Database Home',queryStatus(detail.home_status)],['Database Home',detail.db_home_id??'Não informado'],
      ['CDB / contêiner',detail.parent_name??(detail.parent_id?'Não retornado nesta coleta':detail.resource_type==='PluggableDatabase'?'Vínculo CDB não confirmado':'Não informado / não se aplica')],['Identificador do contêiner',detail.parent_id??'Não informado'],
      ['Listagem de PDBs',queryStatus(detail.pdb_list_status)],['PDBs retornados nessa listagem',detail.pdb_count==null?'Não disponível':String(detail.pdb_count)],['Presença na listagem do CDB',detail.listed_in_parent===true?'Listado':detail.listed_in_parent===false?'Não retornado pela listagem':'Não confirmada / não se aplica'],
      ['DB system',detail.db_system_id??'Não informado'],['VM cluster',detail.vm_cluster_id??'Não informado'],['Região',detail.region],['Compartimento',detail.compartment_name??detail.compartment_id],['Fonte do registro',detail.source],['Detalhe',detail.detail_status==='passed'?'Confirmado na API':'Não confirmado; preservada a descoberta'],
    ] as [string,string][]).map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>{detail.parent_id&&<button className="button secondary" onClick={()=>scopeTo(detail.parent_id!)}>Ver contêiner e vínculos</button>}</>}</dialog>
  </section>;
}
