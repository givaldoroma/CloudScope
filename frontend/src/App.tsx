import { useEffect, useRef, useState } from 'react';
import { emptyFilters, mean, money, recordsCsv } from './analytics';
import { exportRecords, loadDashboard, staticMode } from './data';
import { Icon, type IconName } from './icons';
import type { CostRecord, Dashboard, Filters } from './types';
import InventoryPanel from './InventoryPanel';
import DatabasePanel from './DatabasePanel';
import BackupPanel from './BackupPanel';
import FinancePanel from './FinancePanel';

const palette = ['#188b76', '#7486df', '#bc99da', '#d2ad5c', '#5fadc2'];
const dateLabel = (value: string, options: Intl.DateTimeFormatOptions = { day: '2-digit', month: 'short' }) =>
  new Date(value.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('pt-BR', { ...options, timeZone: 'UTC' });
const serviceIcon = (service: string): IconName => service === 'Database' ? 'database' : service === 'Compute' ? 'cloud' : 'rows';
const plural = (count: number | undefined, singular: string, multiple: string) => count === 1 ? singular : multiple;

function Evolution({ daily, currency }: { daily: Dashboard['daily']; currency: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const width = 840, height = 236, left = 60, right = 22, top = 22, bottom = 40;
  const values = daily.map(day => Number(day.amount)); // Apenas geometria; cálculos monetários permanecem decimais.
  const min = Math.min(0, ...values), max = Math.max(0, ...values) || 1;
  const first = new Date(daily[0]?.date ?? '2026-01-01').getTime();
  const last = new Date(daily.at(-1)?.date ?? '2026-01-01').getTime();
  const x = (i: number) => left + (daily.length === 1 ? .5 : (new Date(daily[i].date).getTime() - first) / (last - first)) * (width - left - right);
  const y = (amount: number) => height - bottom - (amount - min) / (max - min) * (height - top - bottom);
  const sections: number[][] = [];
  daily.forEach((day, index) => {
    const gap = index > 0 && new Date(day.date).getTime() - new Date(daily[index - 1].date).getTime() > 86400000;
    if (!index || gap) sections.push([]);
    sections.at(-1)!.push(index);
  });
  if (!daily.length) return <div className="chart-empty">Nenhum custo disponível para este recorte.</div>;
  return <div className="evolution">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Evolução diária dos custos em ${currency}; ${daily.length} dias com registros.`}>
      <defs><linearGradient id="cost-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#45ac94" stopOpacity=".24" /><stop offset="100%" stopColor="#45ac94" stopOpacity=".015" /></linearGradient></defs>
      {[0, 1, 2, 3, 4].map(tick => { const amount = min + (max - min) * tick / 4; return <g key={tick}>
        <line x1={left} x2={width - right} y1={y(amount)} y2={y(amount)} stroke="#e9edf1" strokeDasharray="3 5" />
        <text x={left - 12} y={y(amount) + 4} textAnchor="end" fill="#8b94a4" fontSize="11">{new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1, notation: 'compact' }).format(amount)}</text>
      </g>; })}
      {sections.map((section, i) => { const line = section.map((index, j) => `${j ? 'L' : 'M'} ${x(index)} ${y(values[index])}`).join(' '); return <g key={i}>
        <path d={`${line} L ${x(section.at(-1)!)} ${y(0)} L ${x(section[0])} ${y(0)} Z`} fill="url(#cost-fill)" />
        <path d={line} stroke="#188b76" strokeWidth="2.7" fill="none" strokeLinejoin="round" />
      </g>; })}
      {daily.map((day, index) => <g key={day.date} onMouseEnter={() => setHover(index)} onMouseLeave={() => setHover(null)}>
        <circle cx={x(index)} cy={y(values[index])} r={hover === index ? 6 : 4} fill="#fff" stroke="#188b76" strokeWidth="2.5" />
        <rect x={x(index) - 24} y={top - 10} width="48" height={height - bottom - top + 20} fill="transparent"><title>{dateLabel(day.date)}: {money(day.amount, currency)}</title></rect>
        <text x={x(index)} y={height - 12} textAnchor="middle" fill="#8b94a4" fontSize="11">{dateLabel(day.date)}</text>
      </g>)}
      {hover !== null && daily[hover] && <g pointerEvents="none">
        <rect x={Math.max(65, Math.min(665, x(hover) - 75))} y="0" width="150" height="32" rx="8" fill="#193c35" />
        <text x={Math.max(140, Math.min(740, x(hover)))} y="21" textAnchor="middle" fill="white" fontSize="12">{money(daily[hover].amount, currency)}</text>
      </g>}
    </svg>
  </div>;
}

function Metric({ title, value, detail, icon, color, featured }: { title: string; value: string; detail: string; icon: IconName; color: string; featured?: boolean }) {
  return <article className={`metric ${featured ? 'featured' : ''}`}>
    <div className="metric-top"><span>{title}</span><span className={`metric-icon ${color}`}><Icon name={icon} /></span></div>
    <strong>{value}</strong><div className="metric-detail">{featured && <span className="tiny-dot" />}{detail}</div>
  </article>;
}

export default function App() {
  const [filters, setFilters] = useState<Filters>({ ...emptyFilters });
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState('');
  const [detail, setDetail] = useState<CostRecord | null>(null);
  const [about, setAbout] = useState(false);
  const [section, setSection] = useState('overview');
  const initialized = useRef(false);
  const modalRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    document.title = section === 'finance' ? 'CloudScope · Créditos e projeções' : section === 'backups' ? 'CloudScope · Backups e proteção' : section === 'databases' ? 'CloudScope · Bancos, CDBs e PDBs' : section === 'inventory' ? 'CloudScope · Inventário' : 'CloudScope · Visão geral de custos';
  }, [section]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError(''); setNotice('');
    const timer = window.setTimeout(() => {
      loadDashboard(filters, controller.signal).then(response => {
        if (controller.signal.aborted) return;
        setData(response);
        if (!initialized.current && response.metadata) {
          initialized.current = true;
          setFilters(previous => ({ ...previous, date_from: response.metadata!.date_min,
            date_to: response.metadata!.date_max, currency: response.metadata!.selected_currency }));
        }
      }).catch(cause => {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Falha ao consultar os dados.');
      }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    }, 180);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [filters, refresh]);

  useEffect(() => {
    if (detail || about) modalRef.current?.showModal();
    else modalRef.current?.close();
  }, [detail, about]);

  const change = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    setFilters(previous => ({ ...previous, [key]: value, page: key === 'page' ? Number(value) : 1 }));
  };
  const closeModal = () => { setDetail(null); setAbout(false); };
  const navigate = (target: string) => { setSection(target); window.requestAnimationFrame(() => document.getElementById(target)?.scrollIntoView({ behavior: 'smooth', block: 'start' })); };
  const openAbout = () => {
    if (section !== 'inventory' && section !== 'databases' && section !== 'backups' && section !== 'finance') { setAbout(true); return; }
    const coverage = document.querySelector<HTMLDetailsElement>('.regional-coverage') ?? document.querySelector<HTMLDetailsElement>(section === 'finance' ? '.finance-coverage' : section === 'backups' ? '.backup-coverage' : section === 'databases' ? '.database-coverage' : '.inventory-coverage');
    if (coverage) { coverage.open = true; coverage.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
  };
  const metadata = data?.metadata;
  const aggregated = metadata?.source_type === 'OCI_USAGE_API';
  const currency = metadata?.selected_currency ?? filters.currency ?? 'USD';
  const kindLabel = !metadata ? 'Tipo não disponível' : metadata.kind === 'synthetic' ? 'Dados fictícios' : metadata.kind === 'partial' ? 'Dados parciais' : 'Dados observados';
  const stats = data?.summary;
  const activeFilters = Boolean(filters.service || filters.region || filters.compartment || filters.q);
  const clear = () => setFilters({ ...emptyFilters, currency: metadata?.selected_currency ?? '',
    date_from: metadata?.date_min ?? '', date_to: metadata?.date_max ?? '' });

  async function download() {
    if (!metadata || !stats?.rows || loading) return;
    setExporting(true); setNotice('');
    try {
      const rows = await exportRecords(filters, metadata.version);
      const blob = new Blob([recordsCsv(rows)], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a'); link.href = url; link.download = `cloudscope-custos-${currency}.csv`; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice(`${rows.length} registros filtrados exportados com ${metadata.precision_scale ?? 8} casas decimais.`);
    } catch (cause) { setNotice(cause instanceof Error ? cause.message : 'Falha ao exportar.'); }
    finally { setExporting(false); }
  }

  return <div className="app-shell">
    <a className="skip-link" href={section === 'finance' ? '#finance' : section === 'backups' ? '#backups' : section === 'databases' ? '#databases' : section === 'inventory' ? '#inventory' : '#overview'}>Ir para o conteúdo</a>
    <aside className="sidebar" aria-label="Navegação principal">
      <a className="brand" href="#overview" aria-label="CloudScope início" onClick={event => { event.preventDefault(); navigate('overview'); }}><span className="brand-mark"><Icon name="scope" size={24} /></span><span>Cloud<span className="brand-light">Scope</span><small>CLOUD INTELLIGENCE</small></span></a>
      <div className="workspace"><span className="workspace-icon"><Icon name="cloud" /></span><span>{metadata?.kind === 'synthetic' || staticMode ? 'Ambiente demonstração' : 'Ambiente local'}<small>Oracle Cloud Infrastructure</small></span><span className="online-dot" /></div>
      <p className="nav-label">EXPLORAR</p>
      <nav>
        <button className={`nav-item ${section === 'overview' ? 'active' : ''}`} onClick={() => navigate('overview')}><Icon name="grid" />Visão geral<span className="nav-indicator" /></button>
        <button className={`nav-item ${section === 'records' ? 'active' : ''}`} onClick={() => navigate('records')}><Icon name="rows" />Registros de custos</button>
        <button className={`nav-item ${section === 'inventory' ? 'active' : ''}`} onClick={() => navigate('inventory')}><Icon name="cloud" />Inventário</button>
        <button className={`nav-item ${section === 'databases' ? 'active' : ''}`} onClick={() => navigate('databases')}><Icon name="database" />Bancos e CDB/PDB</button>
        <button className={`nav-item ${section === 'backups' ? 'active' : ''}`} onClick={() => navigate('backups')}><Icon name="shield" />Backups e proteção</button>
        <button className={`nav-item ${section === 'finance' ? 'active' : ''}`} onClick={() => navigate('finance')}><Icon name="wallet" />Créditos e projeções</button>
        <button className="nav-item" onClick={openAbout}><Icon name="info" />Sobre os dados</button>
      </nav>
      <p className="nav-label future-label">NO HORIZONTE <span>Próximas fases</span></p>
      <div className="future-nav" aria-label="Módulos planejados">
        {([['shield', 'Segurança e auditoria'], ['network', 'Redes e topologia']] as [IconName, string][]).map(([icon, label]) => <div key={label}><Icon name={icon} /><span>{label}</span></div>)}
      </div>
      <div className="sidebar-bottom"><div className="insight-card"><span className="insight-symbol"><Icon name="scope" size={25} /></span><strong>Clareza para decidir.</strong><p>Explore seus custos, um recorte de cada vez.</p><button onClick={openAbout}>Conheça a origem dos dados <Icon name="arrow" size={15} /></button></div><div className="sidebar-foot"><span className="avatar">CS</span><span>CloudScope<small>Portfólio · v0.8.0</small></span></div></div>
    </aside>

    <div className="main-shell">
      <header className="topbar"><div className="breadcrumbs"><Icon name="cloud" size={17} /><span>CloudScope</span><span className="slash">/</span><strong>{section === 'finance' ? 'Créditos e projeções' : section === 'backups' ? 'Backups e proteção' : section === 'databases' ? 'Bancos / CDB / PDB' : section === 'inventory' ? 'Inventário' : 'Custos'}</strong></div><div className="topbar-right"><span className={`source-badge ${metadata?.kind === 'synthetic' || staticMode ? 'demo' : ''}`}><span className="tiny-dot" />{section === 'finance' ? staticMode ? 'Dados fictícios' : 'Finanças locais' : section === 'backups' ? staticMode ? 'Dados fictícios' : 'Proteção local' : section === 'databases' ? staticMode ? 'Dados fictícios' : 'Bancos locais' : section === 'inventory' ? staticMode ? 'Dados fictícios' : 'Inventário local' : metadata ? kindLabel : staticMode ? 'Dados fictícios' : 'Aplicação local'}</span><span className="topbar-separator" /><span className="topbar-label">{staticMode ? 'DEMONSTRAÇÃO PÚBLICA' : 'WORKSPACE LOCAL'}</span></div></header>
      <main>
        {section === 'finance' ? <FinancePanel /> : section === 'backups' ? <BackupPanel /> : section === 'databases' ? <DatabasePanel /> : section === 'inventory' ? <InventoryPanel /> : <><section id="overview" className="page-heading"><div><div className="eyebrow"><span /> VISIBILIDADE FINANCEIRA</div><h1>Visão geral de custos</h1><p>Um olhar claro sobre o consumo da sua nuvem.</p></div><div className="heading-actions"><button className="button secondary" onClick={() => setRefresh(value => value + 1)} disabled={loading} aria-label="Atualizar dados"><Icon name="refresh" size={16} /><span>Atualizar</span></button><button className="button primary" onClick={download} disabled={loading || exporting || !stats?.rows || Boolean(error)}><Icon name="download" size={17} />{exporting ? 'Exportando…' : 'Exportar CSV'}</button></div></section>

        <div className="context-line"><span><span className="online-dot" />{staticMode ? 'Demonstração estática · sem conexão com a OCI' : !metadata ? 'Aguardando leitura da base local' : metadata.kind === 'synthetic' ? 'Demonstração local · sem credenciais OCI' : 'Base local importada · consulta somente leitura'}</span><button onClick={() => setAbout(true)}>Origem e cobertura <Icon name="info" size={14} /></button></div>

        <section className="filter-panel" aria-label="Filtros de custos"><div className="filter-heading"><Icon name="filter" size={17} /><strong>Seu recorte</strong><span>Todos os indicadores acompanham os filtros</span><button onClick={clear}>Limpar filtros</button></div><div className="filter-grid">
          <label className="period-filter">Período <span className="label-hint">UTC</span><span className="date-inputs"><input type="date" aria-label="Data inicial" value={filters.date_from} onChange={event => change('date_from', event.target.value)} /><span>→</span><input type="date" aria-label="Data final" value={filters.date_to} onChange={event => change('date_to', event.target.value)} /></span></label>
          <label>Serviço<select value={filters.service} onChange={event => change('service', event.target.value)}><option value="">Todos os serviços</option>{data?.options?.services.map(value => <option key={value} value={value}>{value}</option>)}</select></label>
          <label>Região<select value={filters.region} onChange={event => change('region', event.target.value)}><option value="">Todas as regiões</option>{data?.options?.regions.map(value => <option key={value ?? '__unknown__'} value={value ?? '__unknown__'}>{value ?? 'Não informada'}</option>)}</select></label>
          <label>Compartimento<select value={filters.compartment} onChange={event => change('compartment', event.target.value)}><option value="">Todos os compartimentos</option>{data?.options?.compartments.map(value => <option key={`${value.id}-${value.name}`} value={value.id ?? '__unknown__'}>{value.name ?? value.id ?? 'Não informado'}</option>)}</select></label>
          <label className="currency-filter">Moeda<select value={filters.currency} onChange={event => change('currency', event.target.value)}>{!data?.options && <option value="">—</option>}{data?.options?.currencies.map(value => <option key={value} value={value}>{value}</option>)}</select></label>
        </div></section>

        {notice && <div className="notice" role="status"><Icon name="info" size={16} />{notice}<button aria-label="Fechar aviso" onClick={() => setNotice('')}><Icon name="close" size={15} /></button></div>}
        {loading && <div className="loading-note" role="status">Consultando seu recorte…</div>}
        {error ? <div className="error-panel" role="alert"><Icon name="info" /><div><strong>Não foi possível exibir os custos</strong><p>{error}</p><button className="button secondary" onClick={() => setRefresh(value => value + 1)}>Tentar novamente</button></div></div>
        : data?.status === 'no_data' ? <div className="empty-panel"><Icon name="database" size={38} /><h2>Nenhum relatório importado</h2><p>Importe um CSV com o roteiro local para começar. A falta de dados não representa consumo zero.</p></div>
        : <div className={loading ? 'dashboard-content is-loading' : 'dashboard-content'} aria-busy={loading}>
          <section className="metrics" aria-label="Indicadores de custos">
            <Metric title="Custo total do período" value={money(stats?.total, currency)} detail={stats?.rows ? `${currency} · custo importado` : 'Sem registros para este recorte'} icon="wallet" color="green" featured />
            <Metric title="Média por dia com registros" value={money(mean(stats?.total, stats?.days_with_records ?? 0), currency)} detail={`${stats?.days_with_records ?? '—'} ${plural(stats?.days_with_records, 'dia com registros', 'dias com registros')} · sem projeção`} icon="calendar" color="blue" />
            <Metric title="Serviços no recorte" value={stats ? String(stats.service_count) : '—'} detail={`${stats?.region_count ?? '—'} ${plural(stats?.region_count, 'região informada', 'regiões informadas')} · ${stats?.compartment_count ?? '—'} ${plural(stats?.compartment_count, 'compartimento informado', 'compartimentos informados')}`} icon="cloud" color="purple" />
            <Metric title="Registros de custos" value={stats ? stats.rows.toLocaleString('pt-BR') : '—'} detail={aggregated ? 'Agrupamentos diários · sem duplicação' : 'Linhas validadas · sem duplicação'} icon="rows" color="gold" />
          </section>

          {data?.status === 'no_matches' && <div className="no-matches" role="status"><Icon name="search" /><div><strong>Nenhum registro encontrado</strong><p>Ajuste o período, os filtros ou a busca. Nenhum custo foi presumido como zero.</p></div><button onClick={clear}>Limpar recorte</button></div>}

          <section className="charts-grid" aria-label="Análise visual dos custos">
            <article className="panel evolution-panel"><div className="panel-heading"><div><h2>Evolução dos custos</h2><p>Custos diários nos intervalos importados</p></div><span className="subtle-pill"><span className="tiny-dot" />{currency || 'USD'}</span></div><Evolution daily={data?.daily ?? []} currency={currency} /><div className="chart-foot"><span><span className="tiny-dot" />Custo importado</span><span>Sem preenchimento de dias ausentes</span></div></article>
            <article className="panel services-panel"><div className="panel-heading"><div><h2>Custos por serviço</h2><p>Distribuição do recorte selecionado</p></div><span className="square-icon"><Icon name="cloud" size={17} /></span></div><div className="service-bars" tabIndex={0} aria-label="Lista de custos por serviço, com rolagem">{data?.services.length ? data.services.map((item, index) => {
              const max = Math.max(...data.services.map(value => Math.abs(Number(value.amount)))) || 1;
              return <button key={item.service} className="service-bar" onClick={() => change('service', item.service)} title={`Filtrar ${item.service}`}><span className="service-bar-label"><span className="service-name"><span className="service-color" style={{ background: palette[index % palette.length] }} />{item.service}</span><strong>{money(item.amount, currency)}</strong></span><span className="bar-track"><span style={{ width: `${Math.abs(Number(item.amount)) / max * 100}%`, background: palette[index % palette.length] }} /></span><span className="service-count">{item.rows} registros</span></button>;
            }) : <div className="chart-empty">Sem serviços neste recorte.</div>}</div><div className="service-hint"><Icon name="info" size={13} />Selecione um serviço para detalhar{(data?.services.length ?? 0) > 4 ? ' · role para ver todos' : ''}</div></article>
          </section>

          <section id="records" className="panel records-panel"><div className="records-heading"><div><div className="records-title"><h2>Registros de custos</h2><span className="count-badge">{data?.pagination.total ?? '—'}</span></div><p>Rastreabilidade do arquivo à análise.</p></div><label className="search-field"><Icon name="search" size={17} /><input type="search" aria-label="Buscar registros" placeholder="Buscar recurso, serviço, compartimento…" value={filters.q} onChange={event => change('q', event.target.value)} /></label></div>
            <div className="table-scroll"><table><thead><tr><th>Data <span className="label-hint">UTC</span></th><th>Serviço</th><th>Região</th><th>Compartimento</th><th className="numeric">Custo <span className="label-hint">{currency}</span></th><th><span className="sr-only">Detalhes</span></th></tr></thead><tbody>{data?.records.map(row => <tr key={row.reference_no}>
              <td><strong className="table-date">{dateLabel(row.usage_start, { day: '2-digit', month: '2-digit', year: 'numeric' })}</strong><small>{row.usage_start.slice(11, 16)} UTC</small></td>
              <td><span className={`table-service service-${row.service === 'Database' ? 'db' : row.service === 'Compute' ? 'compute' : 'storage'}`}><Icon name={serviceIcon(row.service)} size={15} />{row.service}</span></td>
              <td><span className="region-text">{row.region ?? 'Não informada'}</span></td><td><span className="compartment-text">{row.compartment_name ?? row.compartment_id ?? 'Não informado'}</span></td>
              <td className="numeric cost-cell" title={`${row.amount} ${row.currency}`}>{money(row.amount, row.currency)}</td><td><button className="row-detail" aria-label={`Ver detalhes de ${row.reference_no}`} onClick={() => setDetail(row)}><Icon name="chevron" size={15} /></button></td>
            </tr>)}</tbody></table>{!data?.records.length && <div className="table-empty">{loading ? 'Carregando registros…' : 'Nenhum registro para exibir.'}</div>}</div>
            <div className="table-footer"><span>{data?.pagination.total ? `${(data.pagination.page - 1) * data.pagination.page_size + 1}–${Math.min(data.pagination.page * data.pagination.page_size, data.pagination.total)} de ${data.pagination.total} registros` : 'Sem registros'}<span className="footer-dot">·</span>Exibição com 2 casas decimais</span><div className="pagination"><button aria-label="Página anterior" onClick={() => change('page', (data?.pagination.page ?? 1) - 1)} disabled={loading || (data?.pagination.page ?? 1) <= 1}><Icon name="chevron" size={14} style={{ transform: 'rotate(180deg)' }} /></button><span>{data?.pagination.page ?? 1} <span className="muted">/ {Math.max(1, data?.pagination.pages ?? 1)}</span></span><button aria-label="Próxima página" onClick={() => change('page', (data?.pagination.page ?? 1) + 1)} disabled={loading || (data?.pagination.page ?? 1) >= (data?.pagination.pages ?? 1)}><Icon name="chevron" size={14} /></button></div></div>
          </section>
        </div>}

        </>}<footer className="page-footer"><span><Icon name="shield" size={14} />{metadata?.kind === 'synthetic' || staticMode ? 'Exemplo inteiramente fictício. Nenhum dado de cliente.' : 'Dados locais. Nenhum envio à OCI ou ao GitHub.'}</span><button onClick={openAbout}>{section === 'finance' ? 'Fontes, escopo dos saldos e premissas' : section === 'backups' ? 'Configuração, histórico e limites da proteção' : section === 'databases' ? 'Metadados e vínculos do plano de controle' : section === 'inventory' ? 'Cobertura limitada às regiões consultadas' : 'Cobertura limitada aos arquivos importados'}<Icon name="arrow" size={13} /></button></footer>
        {activeFilters && <span className="sr-only">Filtros adicionais ativos.</span>}
      </main>
    </div>

    <dialog ref={modalRef} className="detail-dialog" onCancel={closeModal} onClick={event => { if (event.target === modalRef.current) closeModal(); }}>
      <div className="dialog-top"><span className="dialog-icon"><Icon name={detail ? serviceIcon(detail.service) : 'scope'} size={25} /></span><button className="icon-button" onClick={closeModal} aria-label="Fechar detalhes"><Icon name="close" /></button></div>
      {detail ? <><div className="eyebrow">REGISTRO DE CUSTO</div><h2>{detail.service}</h2><p className="dialog-cost">{money(detail.amount, detail.currency)}</p><dl>{([
        [aggregated ? 'Identificador do agrupamento' : 'Referência da fonte', detail.reference_no], ['Recurso', detail.resource_id ?? (aggregated ? 'Não individualizado na consulta agregada' : 'Não informado')],
        ['Região', detail.region ?? 'Não informada'], ['Compartimento', detail.compartment_name ?? 'Não informado'],
        ['Identificador do compartimento', detail.compartment_id ?? 'Não informado'], ['Início (UTC)', detail.usage_start],
        ['Fim (UTC)', detail.usage_end], ['Custo preservado na base', `${detail.amount} ${detail.currency}`],
        ['Origem', metadata?.source_id ?? '—'], ['Tipo', kindLabel],
      ] as [string, string][]).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></>
      : <><div className="eyebrow">TRANSPARÊNCIA DOS DADOS</div><h2>Saiba o que está vendo.</h2><p className="dialog-description">{metadata?.kind === 'synthetic' || staticMode ? 'Este conjunto é inteiramente fictício, criado para demonstrar o CloudScope. Não representa custos de uma organização.' : aggregated ? 'Custos observados da API Cost Analysis da OCI, agregados por dia, serviço, região e compartimento. Não são registros individuais de recurso nem uma fatura. Completude não confirmada.' : 'Esta visão usa exclusivamente os relatórios importados na base local. O tipo é informado pelo responsável pela importação.'}</p><dl><div><dt>Tipo de dado</dt><dd>{kindLabel}</dd></div><div><dt>Fonte</dt><dd>{aggregated ? 'OCI Cost Analysis · consulta diária pelo SDK' : metadata?.source_id ?? 'Nenhuma base disponível'}</dd></div><div><dt>Formato suportado</dt><dd>{metadata?.profile ?? 'oci-proprietary-v1'} (perfil restrito)</dd></div><div><dt>Atualização da base</dt><dd>{metadata?.updated_at ? new Date(metadata.updated_at).toLocaleString('pt-BR') : 'Não disponível'}</dd></div><div><dt>Cobertura</dt><dd>Somente os intervalos presentes na base. Completude não confirmada.</dd></div><div><dt>Moedas e precisão</dt><dd>Uma moeda por recorte, sem conversão. Precisão da base: {metadata?.precision_scale ?? 8} casas decimais. Nenhum arredondamento é aplicado aos fatos importados.</dd></div></dl>{metadata?.connection && <details className="coverage-details"><summary>Cobertura e acessos da conexão OCI</summary><p>Diagnóstico vinculado à última coleta importada, não uma conexão em tempo real.</p><p>Região principal: {metadata.connection.home_region}. {metadata.connection.iam_compartment_count ?? 'Quantidade não verificada de'} compartimentos retornados pelo IAM (ACCESSIBLE). Isso não comprova acesso a todos os serviços.</p><p>Regiões inscritas, sem inventário de recursos realizado em cada uma:</p><ul>{metadata.connection.subscribed_regions.map(item => <li key={item.region}>{item.region}{item.home ? ' · principal' : ''}</li>)}</ul><p>Operações e endpoints consultados:</p><ul>{metadata.connection.operations.map((item, index) => <li key={index}>{item.operation} · {item.region} · {item.status === 'passed' ? 'consulta aprovada' : `indisponível (${item.http_status ?? 'sem status HTTP'} ${item.code ?? ''})`}</li>)}</ul><p>Falha de acesso não significa ausência de recursos ou custo zero. A lista de compartimentos fica no relatório local da conexão.</p></details>}<div className="dialog-note"><Icon name="info" size={19} /><p>Ausência de registros não é consumo zero. Não há projeções nesta versão. {aggregated ? 'Cada atualização substitui o snapshot ativo do mesmo dia, preservando o histórico sem somar revisões.' : 'Arquivos sinalizados como correção exigem validação adicional e são recusados pelo perfil inicial.'}</p></div></>}
    </dialog>
  </div>;
}
