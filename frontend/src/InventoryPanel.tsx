import RegionalCoverage from './RegionalCoverage';
import { useEffect, useRef, useState } from 'react';
import { loadInventory, staticMode } from './data';
import { inventoryFilters, typeName, type Inventory, type InventoryFilters, type InventoryRecord } from './inventory';
import { Icon } from './icons';

const dateTime = (value: string) => new Date(value).toLocaleString('pt-BR', { timeZone: 'UTC' }) + ' UTC';

export default function InventoryPanel() {
  const [filters, setFilters] = useState<InventoryFilters>({ ...inventoryFilters });
  const [data, setData] = useState<Inventory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [detail, setDetail] = useState<InventoryRecord | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    const timer = window.setTimeout(() => {
      loadInventory(filters, controller.signal).then(response => { if (!controller.signal.aborted) setData(response); })
        .catch(cause => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Inventário indisponível.'); })
        .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [filters, refresh]);
  useEffect(() => { if (detail) dialog.current?.showModal(); else dialog.current?.close(); }, [detail]);
  const change = (key: keyof InventoryFilters, value: string | number) => setFilters(previous => ({ ...previous, [key]: value, page: key === 'page' ? Number(value) : 1 }));
  const metadata = data?.metadata, summary = data?.summary;
  const latestFailed = data?.last_attempt && data.last_attempt.status !== 'passed';
  return <section id="inventory" className="inventory-page">
    <div className="page-heading"><div><div className="eyebrow"><span /> VISIBILIDADE DE RECURSOS</div><h1>Inventário de recursos</h1><p>Compute e volumes nas regiões consultadas.</p></div><button className="button secondary" disabled={loading} onClick={() => setRefresh(value => value + 1)} title="Reler a coleta armazenada neste computador"><Icon name="refresh" size={16} />Atualizar</button></div>
    <div className="context-line"><span><span className="online-dot" />{staticMode || metadata?.kind === 'synthetic' ? 'Demonstração · recursos inteiramente fictícios' : 'Inventário local · somente leitura'}</span><span className="subtle-pill">Cobertura parcial</span></div>
    {metadata &&<p className="inventory-caption">{metadata.regional_mode?<>Conjunto regional atualizado em {dateTime(metadata.snapshot_updated_at??metadata.collected_at)}. Datas de cada snapshot na cobertura abaixo.</>:<>Coleta: {dateTime(metadata.collected_at)} · Regiões: {metadata.regions.join(", ")}</>}</p>}
    <section className="filter-panel" aria-label="Filtros do inventário"><div className="filter-heading"><Icon name="filter" size={17} /><strong>Seu inventário</strong><span>Contagens acompanham o recorte</span><button onClick={() => setFilters({ ...inventoryFilters })}>Limpar filtros</button></div><div className="inventory-filters">
      <label>Tipo<select aria-label="Tipo de recurso" value={filters.resource_type} onChange={e => change('resource_type', e.target.value)}><option value="">Todos os tipos</option>{data?.options?.types.map(value => <option key={value} value={value}>{typeName(value)}</option>)}</select></label>
      <label>Região<select aria-label="Região do inventário" value={filters.region} onChange={e => change('region', e.target.value)}><option value="">Todas as consultadas</option>{data?.options?.regions.map(value => <option key={value}>{value}</option>)}</select></label>
      <label>Compartimento<select aria-label="Compartimento do inventário" value={filters.compartment} onChange={e => change('compartment', e.target.value)}><option value="">Todos os retornados</option>{data?.options?.compartments.map(value => <option key={value.id} value={value.id}>{value.name ?? value.id}</option>)}</select></label>
      <label>Estado<select aria-label="Estado do recurso" value={filters.state} onChange={e => change('state', e.target.value)}><option value="">Todos os estados</option>{data?.options?.states.map(value => <option key={value}>{value}</option>)}</select></label>
    </div></section>
    {loading && <p className="loading-note" role="status">Consultando o inventário local…</p>}
    {error ? <div className="error-panel" role="alert"><Icon name="info" /><div><strong>Não foi possível exibir o inventário</strong><p>{error}</p><button onClick={() => setRefresh(value => value + 1)}>Tentar novamente</button></div></div>
      : data?.status === 'no_data' || data?.status === 'failed' ? <div className="empty-panel"><Icon name="cloud" size={36} /><h2>{data.status === 'failed' ? 'Consulta não concluída' : 'Nenhum inventário coletado'}</h2><p>{data.status === 'failed' ? 'A última tentativa não publicou uma coleta válida. Confira os acessos registrados abaixo.' : 'Faça a primeira coleta com o roteiro do inventário.'} A falta de resultados não confirma ausência de recursos.</p></div>
      : data && <div className={loading ? 'is-loading' : ''} aria-busy={loading}>
        {latestFailed && <div className="inventory-warning" role="status"><Icon name="info" size={18} /><span>Há atualização não confirmada. Snapshots válidos permanecem visíveis; confira a cobertura. Data do snapshot mais antigo: {metadata ? dateTime(metadata.collected_at) : 'data não disponível'}.</span></div>}
        {!!metadata?.detail_failures && <div className="inventory-warning" role="status"><Icon name="info" size={18} /><span>{metadata.detail_failures} recursos têm apenas dados do índice de busca; a consulta de detalhes não foi confirmada.</span></div>}
        <section className="metrics inventory-metrics" aria-label="Indicadores do inventário">{([
          ['Recursos identificados', summary?.observed, 'Neste recorte da busca', 'cloud'],
          ['Detalhes confirmados', summary?.verified, 'Pelas APIs dos serviços', 'shield'],
          ['Instâncias Compute', summary?.instances, 'Inclui os estados retornados', 'grid'],
          ['Volumes', summary?.volumes, 'Bloco e boot no recorte', 'database'],
        ] as const).map(([title, value, caption, icon]) => <article className="metric" key={title}><div className="metric-top"><span>{title}</span><span className="metric-icon green"><Icon name={icon} /></span></div><strong>{value?.toLocaleString('pt-BR') ?? '—'}</strong><div className="metric-detail">{caption}</div></article>)}</section>
        <section className="panel records-panel"><div className="records-heading"><div><div className="records-title"><h2>Recursos observados</h2><span className="count-badge">{data.pagination.total ?? '—'}</span></div><p>Estado e capacidade informados pelas fontes da coleta.</p></div><label className="search-field"><Icon name="search" size={17} /><input type="search" aria-label="Buscar no inventário" placeholder="Buscar nome, recurso, shape…" value={filters.q} onChange={e => change('q', e.target.value)} /></label></div>
          <div className="table-scroll"><table className="inventory-table"><thead><tr><th>Recurso</th><th>Tipo</th><th>Estado</th><th>Região e compartimento</th><th>Capacidade</th><th>Detalhes</th></tr></thead><tbody>{data.records.map(row => <tr key={`${row.region}-${row.resource_id}`}>
            <td><button className="inventory-name" onClick={() => setDetail(row)}>{row.display_name ?? row.resource_id}</button><small>{row.detail_status === 'passed' ? 'Detalhes confirmados' : 'Somente índice de busca'}</small></td>
            <td>{typeName(row.resource_type)}</td><td><span className={`inventory-state ${row.state === 'RUNNING' || row.state === 'AVAILABLE' ? 'healthy' : ''}`}>{row.state ?? 'Não informado'}</span></td>
            <td>{row.region}<small>{row.compartment_name ?? row.compartment_id}</small></td><td>{row.resource_type === 'Instance' ? <>{row.ocpus == null ? '—' : `${row.ocpus} OCPUs`}<small>{row.memory_gbs == null ? 'Memória não informada' : `${row.memory_gbs} GB de memória`}</small></> : row.size_gbs == null ? 'Não informada' : `${row.size_gbs} GB`}</td>
            <td><button className="row-detail" aria-label={`Detalhes de ${row.display_name ?? row.resource_id}`} onClick={() => setDetail(row)}><Icon name="chevron" size={15} /></button></td>
          </tr>)}</tbody></table>{!data.records.length && <div className="table-empty">{data.status === 'empty_index' ? 'A busca não retornou recursos acessíveis nos tipos e regiões consultados. Isso não comprova ausência na conta.' : 'Nenhum recurso corresponde aos filtros.'}</div>}</div>
          <div className="table-footer"><span>{data.pagination.total ?? 0} recursos no recorte</span><div className="pagination"><button aria-label="Página anterior do inventário" disabled={loading || data.pagination.page <= 1} onClick={() => change('page', data.pagination.page - 1)}><Icon name="chevron" size={14} style={{ transform: 'rotate(180deg)' }} /></button><span>{data.pagination.page} / {Math.max(1, data.pagination.pages)}</span><button aria-label="Próxima página do inventário" disabled={loading || data.pagination.page >= data.pagination.pages} onClick={() => change('page', data.pagination.page + 1)}><Icon name="chevron" size={14} /></button></div></div>
        </section>
      </div>}
    {(metadata || data?.last_attempt) && <details className="panel inventory-coverage"><summary>Regiões, fontes e acessos</summary><p>Descoberta pelo OCI Resource Search e confirmação pelas APIs Compute e Block Volume. O índice tem consistência eventual e retorna somente recursos acessíveis à identidade. A cobertura é limitada às regiões e tipos consultados; não é inventário completo da conta.</p><p>Capacidade é metadado do recurso, sem cálculo de consumo ou custo. Bancos e vínculos CDB/PDB ficam na área Bancos e CDB/PDB. Anexos de discos não fazem parte desta coleta.</p><div className="table-scroll"><table><thead><tr><th>Consulta</th><th>Região</th><th>Chamadas</th><th>Resultado</th></tr></thead><tbody>{(data?.last_attempt?.operations ?? metadata?.operations ?? []).map((item, index) => <tr key={index}><td>{item.operation}</td><td>{item.region}</td><td>{item.calls}</td><td>{item.status === 'passed' ? 'Concluída' : `${item.http_status ?? 'Sem status HTTP'} ${item.code ?? 'Indisponível'}`}</td></tr>)}</tbody></table></div></details>}
    <RegionalCoverage rows={metadata?.regional_coverage??data?.last_attempt?.regional_coverage} module="Compute e volumes" onSelect={region=>setFilters({...inventoryFilters,region})}/>
    <dialog ref={dialog} className="detail-dialog" onCancel={() => setDetail(null)} onClick={e => { if (e.target === dialog.current) setDetail(null); }}><div className="dialog-top"><span className="dialog-icon"><Icon name="cloud" size={25} /></span><button className="icon-button" aria-label="Fechar detalhes do recurso" onClick={() => setDetail(null)}><Icon name="close" /></button></div>{detail && <><div className="eyebrow">RECURSO OBSERVADO</div><h2>{detail.display_name ?? typeName(detail.resource_type)}</h2><dl>{([
      ['Tipo', typeName(detail.resource_type)], ['Identificador', detail.resource_id], ['Estado', detail.state ?? 'Não informado'],
      ['Região', detail.region], ['Compartimento', detail.compartment_name ?? detail.compartment_id], ['Identificador do compartimento', detail.compartment_id],
      ['Domínio de disponibilidade', detail.availability_domain ?? 'Não informado'], ['Criação', detail.time_created ? dateTime(detail.time_created) : 'Não informada'],
      ['Coleta deste registro',detail.observed_at?dateTime(detail.observed_at):'Não informada'], ['Shape', detail.shape ?? 'Não se aplica ou não informado'], ['Fonte do registro', detail.source],
      ['Consulta de detalhe', detail.detail_status === 'passed' ? 'Confirmada na coleta' : 'Não confirmada; metadados do índice'],
    ] as [string, string][]).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></>}</dialog>
  </section>;
}
