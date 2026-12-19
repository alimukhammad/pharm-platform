import {useRef} from 'react';
import {Activity,ArrowUpRight,Database,Globe2,Layers3,Pill,ShieldCheck,TrendingUp,TriangleAlert} from 'lucide-react';
import {gsap,useGSAP,prefersMotion,useDashboardMotion} from '../animations/motion';
import {useLocale} from '../i18n';
import {DEMO,Overview,Series,integer,money} from './model';
import {ChartCard,Donut,HorizontalBars,IngestionChart,QualityChart,TradeChart,EmptyChart} from './Charts';
import RegionMap from './RegionMap';
import DecisionPanel from './DecisionPanel';
type Page='Reports'|'Import Center'|'Medicine Catalogue'|'Reconciliation'|'PharmaGuard'|'PharmaWatch';
function Counter({value,format}:{value:number|null;format:(n:number)=>string}){
 const ref=useRef<HTMLSpanElement>(null);
 useGSAP(()=>{
  if(value===null||!Number.isFinite(value)||!prefersMotion()||!ref.current)return;
  const el=ref.current;const model={n:0};
  gsap.to(model,{n:value,duration:.76,ease:'power2.out',onUpdate:()=>{if(el.isConnected)el.textContent=format(model.n)},onComplete:()=>{el.textContent=format(value)}});
  return ()=>{el.textContent=format(value)};
 },{scope:ref,dependencies:[value,format],revertOnUpdate:true});
 return <><span aria-hidden="true" ref={ref}>{value===null?'—':format(value)}</span><span className="sr-only">{value===null?'Unavailable':format(value)}</span></>
}
function Kpi({title,value,sub,icon:Icon,tone,action,format=integer}:{title:string;value:number|null;sub:string;icon:typeof Pill;tone:string;action:()=>void;format?:(n:number)=>string}){
 const {t}=useLocale();return <button type="button" className={'intel-kpi '+tone} data-reveal onClick={action}><div className="intel-kpi-top"><div className="intel-kpi-icon"><Icon size={19}/></div><ArrowUpRight size={16}/></div><span className="intel-kpi-title">{t(title)}</span><strong><Counter value={value} format={format}/></strong><small>{t(sub)}</small></button>
}
export default function DashboardVisuals({overview,navigate}:{overview:Overview|null;navigate:(p:Page)=>void}){
 const {t}=useLocale();const demo=!overview;const d=overview||DEMO;const ref=useDashboardMotion(d.generated_at);
 const series:Series[]=d.trade.annual_world_series||d.trade.latest_world.map((p:any)=>({classification:p.classificationCode,flow:p.flowCode,points:[p]}));
 const firstImport=series.find(s=>s.flow==='M');const latest=firstImport?.points.slice(-1)[0];
 const importValue=latest?Number(latest.value_usd):null;
 return <div className="intel-visuals" ref={ref} data-testid={demo?'demo-dashboard':'workspace-dashboard'}>
  <div className="intel-mode" data-reveal><div><span className={demo?'mode-dot demo-dot':'mode-dot'}/><strong>{t(demo?'Illustrative hackathon preview':'Authorized workspace snapshot')}</strong><span>{t(demo?'All displayed preview values are invented. Not saved or exported.':'Source records remain independently unverified; synthetic scenarios are separate.')}</span></div><small>{demo?t('Explore without credentials'):new Date(d.generated_at).toLocaleString()}</small></div>
  <DecisionPanel data={d} demo={demo} navigate={navigate}/>
  <div className="intel-kpi-grid">
   <Kpi title="Catalogue source rows" value={d.catalogue.latest?.counts.rows??null} sub={demo?'Illustrative source rows':'Latest eligible source snapshot'} icon={Pill} tone="teal" action={()=>navigate('Medicine Catalogue')}/>
   <Kpi title="Annual medicine imports" value={importValue} sub={latest?latest.period+' · '+firstImport?.classification+' · '+t(demo?'Invented':'World · unverified'):'No reviewed World aggregate.'} icon={Globe2} tone="blue" format={money} action={()=>navigate('PharmaWatch')}/>
   <Kpi title="Source batches" value={d.ingestion.batches} sub={demo?'Illustrative ingestion activity':'All historical statuses'} icon={Database} tone="violet" action={()=>navigate('Import Center')}/>
   <Kpi title="Synthetic scenarios" value={d.scenarios.count} sub="Not actual stock or shortages" icon={Activity} tone="amber" action={()=>navigate('PharmaWatch')}/>
  </div>
  <div className="intel-grid main-viz-grid">
   <ChartCard anchor="trade-evidence" title="Pharmaceutical trade" sub={demo?'Illustrative annual values — invented':'Reviewed World aggregates · exact classification and flow'} action={()=>navigate('PharmaWatch')}><TradeChart key={d.generated_at} series={series} demo={demo}/></ChartCard>
   <ChartCard title="Regional evidence coverage" sub="Geography only · no regional reporting evidence"><RegionMap demo={demo}/></ChartCard>
  </div>
  <div className="intel-grid three-viz-grid">
   <ChartCard title="Ingestion status" sub={demo?'Illustrative source batches':'Historical batch states'} action={()=>navigate('Import Center')}><Donut groups={d.ingestion.statuses} centerLabel="Batches"/></ChartCard>
   <ChartCard anchor="quality-evidence" title="Registry data quality" sub={demo?'Illustrative source completeness':'Latest eligible snapshot · not verified identities'} action={()=>navigate('Medicine Catalogue')}><QualityChart counts={d.catalogue.latest?.counts}/></ChartCard>
   <ChartCard anchor="reconciliation-evidence" title="Reconciliation outcomes" sub={demo?'Illustrative research matches':'Research candidates · not canonical identities'} action={()=>navigate('Reconciliation')}>{d.reconciliation.latest?<HorizontalBars groups={d.reconciliation.latest.groups.match_status}/>:<EmptyChart message="No eligible source comparison."/>}</ChartCard>
  </div>
  <div className="intel-grid main-viz-grid">
   <ChartCard title="Source activity" sub="Source rows and batch counts are not unique medicines." action={()=>navigate('Import Center')}><IngestionChart rows={d.ingestion.by_source_status}/></ChartCard>
   <ChartCard title="Reference currency mix" sub={demo?'Illustrative currency labels':'Latest snapshot currency labels · no conversion'} action={()=>navigate('Medicine Catalogue')}><Donut groups={d.catalogue.latest?.reference_currencies||{}} centerLabel="Source rows"/></ChartCard>
  </div>
  <div className="intel-lab-heading" data-reveal><div className="lab-icon"><ShieldCheck size={23}/></div><div><h2>{t('Synthetic simulation lab')}</h2><p>{t('Invented observations and scenarios only — no actual violations, stock or shortages.')}</p></div></div>
  <div className="intel-grid main-viz-grid">
   <ChartCard title="PharmaGuard review outcomes" sub="Synthetic price observations" action={()=>navigate('PharmaGuard')}><Donut groups={d.guard.groups.outcome} centerLabel="Observations"/></ChartCard>
   <ChartCard title="PharmaWatch scenario risk" sub="Synthetic supply scenarios" action={()=>navigate('PharmaWatch')}><Donut groups={d.scenarios.bands} centerLabel="Scenarios"/></ChartCard>
  </div>
 </div>
}
