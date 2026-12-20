import {GuideTarget} from './WorkspaceGuide';
import {FullDemo, DemoButton, useDemo} from './FullDemo';
import DemoToast from './DemoToast';
import {useLocale} from './i18n';
import {usePageMotion} from './animations/motion';
import Operations from './Operations';
import { API_BASE, PUBLIC_DEMO } from './apiConfig';
import { ExecutiveDashboard, ExecutiveReports } from './Executive';
import PharmaWatch from './PharmaWatch';
import PharmaGuard from './PharmaGuard';
import Reconciliation from './Reconciliation';
import Catalogue from './Catalogue';
import ImportCenter from './ImportCenter';
import { useEffect, useState, useRef } from 'react';
import { type LucideIcon, Activity, AlertCircle, ArrowDownRight, ArrowUpRight, BarChart3, Bell, BookOpen, Check, ChevronDown, CircleHelp, ClipboardList, Database, Download, FileCheck2, FileText, Filter, LayoutDashboard, Menu, MoreHorizontal, Search, Settings, ShieldCheck, SlidersHorizontal, TrendingUp, Upload, Users, X } from 'lucide-react';

type Page = 'Overview'|'PharmaGuard'|'PharmaWatch'|'Medicine Catalogue'|'Reconciliation'|'Data & Sources'|'Import Center'|'Reports'|'Admin';
type NavItem = [Page, LucideIcon];
const intelligence: NavItem[] = [['PharmaGuard', ShieldCheck], ['PharmaWatch', Activity]];
const referencePages: NavItem[] = [['Medicine Catalogue', BookOpen], ['Reconciliation', FileCheck2]];
const management: NavItem[] = [
  ['Data & Sources', Database], ['Import Center', Upload], ['Reports', FileText], ['Admin', Settings]
];

function SidebarNavigation({page, navigate}:{page:Page; navigate:(page:Page)=>void}) {
  const {t} = useLocale();
  const nested = [...referencePages, ...management].some(([name]) => name === page);
  const [expanded, setExpanded] = useState(nested);
  const toggle = useRef<HTMLButtonElement>(null);
  // Keep the current link visible even when a dashboard shortcut opened it.
  useEffect(() => setExpanded(nested), [page, nested]);

  function link([name, Icon]: NavItem) {
    return <button type="button" key={name} className={page === name ? 'nav-item active' : 'nav-item'}
      aria-current={page === name ? 'page' : undefined} onClick={() => navigate(name)}>
      <Icon size={17} aria-hidden="true"/><span>{t(name)}</span>
    </button>;
  }

  return <nav aria-label={t('Menu')}>
    <div className="nav-group">
      <div className="nav-label">{t('WORKSPACE')}</div>
      {link(['Overview', LayoutDashboard])}
    </div>
    <div className="nav-group">
      <div className="nav-label">{t('INTELLIGENCE')}</div>
      {intelligence.map(link)}
    </div>
    <div className="nav-more" onKeyDown={event => {
      if (event.key === 'Escape' && expanded) {
        event.preventDefault();
        setExpanded(false);
        toggle.current?.focus();
      }
    }}>
      <button type="button" ref={toggle} className={nested && !expanded ? 'nav-item active' : 'nav-item'}
        aria-expanded={expanded} aria-controls="more-pages" onClick={() => setExpanded(open => !open)}>
        <MoreHorizontal size={17} aria-hidden="true"/><span>{t('More pages')}</span>
        <ChevronDown className="nav-chevron" size={16} aria-hidden="true"/>
      </button>
      <div id="more-pages" hidden={!expanded}>
        {referencePages.map(link)}
        <div className="nav-label">{t('MANAGEMENT')}</div>
        {management.map(link)}
      </div>
    </div>
  </nav>;
}

const sources=[
{name:'Agency Medpharm portal',type:'Public portal',state:'Unverified',cadence:'To verify',url:'mpa.uz/en'},
{name:'Agency reference-price registry',type:'Public web page',state:'Unverified',cadence:'To verify',url:'mpa.uz/en/reference-prices'},
{name:'State Register of Medicines',type:'Excel archive',state:'Unverified',cadence:'Supplement-based',url:'old.uzpharm-control.uz'},
{name:'UN Comtrade — HS 3004',type:'Public preview API',state:'Unverified',cadence:'To verify',url:'comtrade.un.org'},
{name:'WITS / Comtrade HS 3004 2025',type:'Public web data',state:'Reference only',cadence:'Annual',url:'wits.worldbank.org'},
{name:'National Statistics Committee — imports',type:'Public release',state:'Reference only',cadence:'Publication-based',url:'stat.uz'},
{name:'National Statistics Committee — production',type:'Public release',state:'Reference only',cadence:'Publication-based',url:'stat.uz'},
{name:'Reference-price regulation No. 3735',type:'Public legal text',state:'Reference only',cadence:'As amended',url:'lex.uz'},
{name:'Competition Committee pricing notice',type:'Public enforcement notice',state:'Reference only',cadence:'Historical notice',url:'raqobat.gov.uz'},
{name:'Digital Health Platform FHIR API',type:'Authenticated API',state:'Excluded',cadence:'Authorized access only',url:'dhp.uz'},
{name:'Uzbekistan Open Data Portal',type:'Public portal',state:'Unverified',cadence:'Dataset-dependent',url:'data.egov.uz'},
{name:'Historical medicine dataset',type:'Public dataset',state:'Stale',cadence:'Not current',url:'olddata.gov.uz'},
{name:'Farma procurement platform',type:'Existing government platform',state:'Out of scope',cadence:'Not applicable',url:'pharm.gov.uz'}];
const money=(v:number)=>new Intl.NumberFormat('en-US').format(v)+' UZS';
export type Destination={page:Page; watchView:'Inventory'|'Trade'};
function App(){
 return <FullDemo>{(session,destination)=><Workspace key={session?'demo':'preview'} session={session} destination={destination}/>}</FullDemo>
}
function Workspace({session,destination}:{session:string;destination?:Destination}){
 const {active:demo,start}=useDemo();
 const [guideTarget,setGuideTarget]=useState<HTMLDivElement|null>(null);
 const {t,locale,setLocale}=useLocale();

 const [ingestionToken,setIngestionToken]=useState(session);const [offlineNotice,setOfflineNotice]=useState(false);
 const [page,setPage]=useState<Page>(destination?.page??'Overview'); const [menuOpen,setMenuOpen]=useState(false); const [govRequirements,setGovRequirements]=useState<any[]>([]);
 useEffect(()=>{if(window.location.protocol==='file:')return;const base=API_BASE;fetch(`${base}/api/v1/requirements`).then(r=>r.ok?r.json():Promise.reject()).then(d=>setGovRequirements(d.items||[])).catch(()=>setGovRequirements([]));},[]);
 const [watchStart,setWatchStart]=useState<'Inventory'|'Trade'>(destination?.watchView??'Inventory');
 const menu=useRef<HTMLDialogElement>(null);
 const navClick=(p:Page,watchView:'Inventory'|'Trade'='Inventory')=>{
   menu.current?.close();
   if(window.location.protocol==='file:'&&p!=='Overview'){setOfflineNotice(true);return;}
   if(PUBLIC_DEMO&&!demo&&p!=='Overview'){start({page:p,watchView});return;}
   setOfflineNotice(false);setWatchStart(watchView);setPage(p);
 };
 useEffect(()=>{window.scrollTo(0,0)},[page]);
 const pageRef=usePageMotion(page);

 return <div className={demo?"app-shell visitor":"app-shell"}>
  <dialog id="site-menu" className="sidebar" ref={menu} aria-label={t("Menu")}
    onClose={()=>setMenuOpen(false)}
    onClick={event=>{
      if(event.target===event.currentTarget && event.clientX>=event.currentTarget.getBoundingClientRect().right)
        event.currentTarget.close();
    }}>
   <div className="drawer-heading">
    <strong>{t('Menu')}</strong>
    <button type="button" className="mobile-close" aria-label={t("Close")} onClick={()=>menu.current?.close()}><X size={20}/></button>
   </div>
   <SidebarNavigation page={page} navigate={navClick}/>
   <div className="sidebar-bottom">
    <div className="workspace-note"><ShieldCheck size={18}/><div>
     <strong>{t(demo||PUBLIC_DEMO?'Full demo':'Private workspace')}</strong>
     <small>{t(demo||PUBLIC_DEMO?'Full demo · Synthetic data only. Changes reset on exit, refresh or after 30 minutes.':'Role token required')}</small>
    </div></div>
   </div>
  </dialog>
  <main className="main"><header className="topbar"><div className="top-left">
    <button type="button" className="mobile-menu" aria-label={t("Menu")} aria-haspopup="dialog"
      aria-controls="site-menu" aria-expanded={menuOpen} onClick={()=>{menu.current?.showModal();setMenuOpen(true)}}>
      <Menu size={21}/>
    </button>
    <button type="button" className="brand" aria-label="Pharma Intelligence Platform" title={t('Overview')} onClick={()=>navClick('Overview')}>
      <span className="brand-mark"><Activity size={21}/></span>
      <span className="brand-text">
        <span className="brand-name">PHARMA<span>INTEL</span></span>
        <span className="brand-sub">INTELLIGENCE PLATFORM</span>
      </span>
    </button>
    <strong className="breadcrumb">{t(page)}</strong>
   </div>
   {(page!=='Overview'||(!demo&&!ingestionToken))&&<DemoToast key={page} page={page} onSources={()=>navClick('Data & Sources')}/>}
   <div className="top-actions">
    <div className="system-status"><span className="status-dot"/>{t(demo||PUBLIC_DEMO?'Full demo':'Local prototype')}</div>
    <select aria-label="Language / Til / Язык" value={locale} onChange={e=>setLocale(e.target.value as typeof locale)} className="locale-select"><option value="en">English</option><option value="uz">O‘zbekcha</option><option value="ru">Русский</option></select>
    {(demo||(!ingestionToken&&page!=='Overview'))&&<DemoButton/>}
    <div className="guide-slot" ref={setGuideTarget}/>
   </div></header>
  <div className="content">
   <div ref={pageRef} className="page-surface">{offlineNotice&&<div role="status" className="notice notice-blue">{t("Offline demo: run the full application for protected modules.")}</div>}{page==='Overview'&&<ExecutiveDashboard token={ingestionToken} setToken={setIngestionToken} navigate={navClick}/>}
   <GuideTarget.Provider value={guideTarget}>
   {page==='PharmaGuard'&&<PharmaGuard token={ingestionToken} setToken={setIngestionToken}/>}
   {page==='PharmaWatch'&&<PharmaWatch initialView={watchStart} token={ingestionToken} setToken={setIngestionToken}/>}
   </GuideTarget.Provider>
   {page==='Reconciliation'&&<Reconciliation token={ingestionToken} setToken={setIngestionToken}/>}
   {page==='Medicine Catalogue'&&<Catalogue token={ingestionToken} setToken={setIngestionToken}/>}
   {page==='Import Center'&&<ImportCenter token={ingestionToken} setToken={setIngestionToken}/>}
   {page==='Data & Sources'&&<><div className="page-heading"><div><div className="eyebrow">MANAGEMENT / DATA GOVERNANCE</div><h1>{t("Data & Sources")}</h1><p>Source catalogue, access verification and ingestion readiness.</p></div><button className="btn btn-secondary" onClick={()=>setPage('Import Center')}><Upload size={15}/>{t(demo?'Try sample import':'Upload authorized file')}</button></div><div className="notice notice-amber"><AlertCircle size={17}/><div><strong>{t("Week 1 verification required")}</strong><p>Confirm download behavior, schema, pagination, terms/licensing, update cadence and provenance before enabling any connector.</p></div></div><div className="metric-grid three"><Metric label={t("Registered sources")} value={String(sources.length)} sub="From approved evidence register" icon={Database} tone="blue"/><Metric label={t("Verified connectors")} value="0" sub="No live ingestion enabled" icon={Check} tone="amber"/><Metric label={t("Latest successful sync")} value="—" sub="No source fetches performed" icon={Activity} tone="purple"/></div><div className="panel" style={{marginTop:18,padding:22}}><div className="panel-head"><div><h3>{t("Government-derived product requirements")}</h3><p>Requirements extracted from public Uzbekistan legal and registry sources, with evidence status and acceptance criteria.</p></div><span className="pill pill-blue">{govRequirements.length} TRACEABLE REQUIREMENTS</span></div>{govRequirements.map((r:any)=><div className="source-row" key={r.id} style={{alignItems:'start',padding:'14px 0'}}><div className="source-symbol"><FileCheck2 size={16}/></div><div className="source-info"><strong>{r.title}</strong><small>{r.id} · {r.module} · Evidence: {r.evidence_status} · Implementation: {r.implementation_status}</small><p style={{margin:'7px 0',fontSize:13,color:'#52647a'}}>{r.requirement}</p><small>{r.acceptance_criteria?.join(' • ')}</small><small><a href={r.source_url} target="_blank" rel="noreferrer">Source: {r.source_url}</a> · {r.source_locator}</small></div><span className="pill pill-amber">{r.evidence_status==='public_text_reviewed'?'Text reviewed':'Page observed'}</span></div>)}{govRequirements.length===0&&<p className="muted">Government requirements endpoint unavailable. Start the API to load the register.</p>}</div><div className="panel table-panel"><div className="panel-head"><div><h3>{t("Source catalogue")}</h3><p>Access mode and validation status</p></div></div><div className="table-wrap"><table><thead><tr><th>SOURCE</th><th>ACCESS MODE</th><th>VERIFICATION</th><th>EXPECTED CADENCE</th><th>LAST FETCHED</th><th/></tr></thead><tbody>{sources.map(s=><tr key={s.name}><td><strong>{s.name}</strong><small>{s.url}</small></td><td>{s.type}</td><td><span className="pill pill-amber">{s.state}</span></td><td>{s.cadence}</td><td>Not fetched</td><td></td></tr>)}</tbody></table></div></div><div className="panel import-panel"><h3>{t("Authorized source files")}</h3><p>Use the protected Import Center to archive and validate a source. Research matching is available in Reconciliation after indexing eligible inputs.</p><button className="btn btn-primary" onClick={()=>setPage('Import Center')}><Upload size={15}/>{t("Open Import Center")}</button></div><div className="panel checklist-panel"><div className="panel-head"><div><h3>{t("Source validation checklist")}</h3><p>Required before production ingestion</p></div><span className="pill pill-amber">NOT STARTED</span></div>{['Download / API behavior verified','Schema, fields and data types documented','Pagination and row limits tested','Terms, license and reuse rights reviewed','Publication cadence and freshness recorded','Raw artifact, checksum and provenance captured'].map((x,i)=><div className="check-row" key={x}><span className="empty-check"/>{x}<span className="check-owner">Week 1 · {i<2?'Data engineering':'PM / Legal'}</span></div>)}</div></>}
   {page==='Reports'&&<ExecutiveReports token={ingestionToken} setToken={setIngestionToken}/>}
   {page==='Admin'&&<><div className="page-heading"><div><div className="eyebrow">MANAGEMENT / CONFIGURATION</div><h1>{t("Administration")}</h1><p>Prototype roles, rule governance and audit readiness.</p></div></div><div className="panel"><div className="panel-head"><div><h3>{t("Role model")}</h3><p>Implemented local role groups; individual identity and production SSO are pending</p></div></div>{[['ExecutiveViewer','National overview, dashboards and reports'],['Analyst','Research evidence and synthetic scenario/observation creation'],['DataAdmin','Source configuration, ingestion and data quality'],['Reviewer','Alert review, assignment and decision notes']].map(([a,b])=><div className="role-row" key={a}><div className="role-icon"><Users size={17}/></div><div><strong>{a}</strong><small>{b}</small></div><span className="pill pill-blue">{t("Local token")}</span></div>)}</div><Operations token={ingestionToken} setToken={setIngestionToken}/><div className="panel audit-panel"><div className="panel-head"><div><h3>{t("Governance controls")}</h3><p>{t("Implementation status")}</p></div></div>{[['Audit events','Persisted role/time/status; not signed'],['Versioned deterministic rules','Demo rule versions'],['Secrets in environment variables','Generated for local deployment'],['Local token enforcement; production HTTPS and SSO','Production deployment pending'],['Migration checksums and readiness','Implemented'],['Backup and recovery','Local tools; deployment drill required']].map(([a,b])=><div className="source-row" key={a}><div className="source-symbol"><FileCheck2 size={16}/></div><div className="source-info"><strong>{a}</strong></div><span className="pill pill-amber">{b}</span></div>)}</div></>}
   </div><footer className="footer"><span>PHARMA INTELLIGENCE PLATFORM <span className="footer-sep">·</span> {t("PROTOTYPE V0.13")}</span><span>Asia/Tashkent <span className="footer-sep">·</span>{t("Decision support only")}</span></footer>
  </div></main>

 </div>
}
function Metric({label,value,sub,icon:Icon,tone}:{label:string;value:string;sub:string;icon:any;tone:string}){const {t}=useLocale();return <div className="metric-card"><div className="metric-top"><span>{t(label)}</span><div className={`metric-icon ${tone}`}><Icon size={17}/></div></div><div className="metric-value">{value}</div><div className="metric-sub">{sub}</div></div>}
function ReportCard({icon:Icon,title,desc}:{icon:any;title:string;desc:string}){
 const {t}=useLocale();
return <div className="report-card"><div className="report-icon"><Icon size={20}/></div><h3>{title}</h3><p>{desc}</p><button className="text-link">{t("Prepare report")} <ArrowUpRight size={14}/></button></div>}
export default App;
