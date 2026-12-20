import {focusEvidence} from './animations/motion';
import {useDemoLoad, workspaceFetch} from './FullDemo';
import {ColumnFilters, DetailTable, FilterTable, setColumns} from './ColumnFilters';
import WorkspaceGuide from './WorkspaceGuide';
import {Plus, X} from 'lucide-react';
import {ChartCard,Donut,HorizontalBars} from './dashboard/Charts';
import RegionMap from './dashboard/RegionMap';
import {useLocale} from './i18n';
import { API_BASE } from './apiConfig';
import {useState} from 'react';
const base=API_BASE;
const text=(v:unknown)=>v===null||v===undefined||v===''?'—':String(v);
const fmt=(v:string|null|undefined)=>{if(v==null)return '—';const a=v.split('.');return a[0].replace(/\B(?=(\d{3})+(?!\d))/g,',')+(a.length>1?'.'+a[1]:'')};
const flow=(f:string)=>f==='M'?'Imports':'Exports';
type Trade={batch_id:string;ordinal:number;period:string;flowCode:string;classificationCode:string;partnerCode:number;partnerISO:string;partner_desc:string|null;value_usd:string;weight_kg:string;isReported:boolean;isAggregate:boolean;isNetWgtEstimated:boolean;isQtyEstimated:boolean;source_date:string|null;uploaded_at:string;sha256:string;source_url:string;filename:string;locator:string;scope:string;data_class:string;level:string;review_status:string};
type Dimensions={count:number;world_count:number;non_world_count:number;periods:string[];classifications:string[];partner_codes:number[];flows:string[];role:string;notice:string};
type Compare={classification_code:string;flow:string;partner_code:number;status:string;reason:string;year_from:number;year_to:number;from_record:Trade|null;to_record:Trade|null;metrics:Record<string,{unit:string;delta:string;change_pct:string|null;percent_note:string}>;notice:string;rule_version:string;limitations:string[]};
type ScenarioInput={is_synthetic:boolean;product:string;region:string;available_units:number;avg_daily_demand:string;lead_time_days:string};
type Scenario={id:string;created_at:string;actor:string;payload_sha256:string;risk_band:string;input:ScenarioInput;result:{days_cover:string;projected_gap_days:string;projected_unmet_units:string;demand_during_lead_units:string;rule_version:string;assumptions:string[];methodology:Record<string,string>;notice:string}};
type Rows<T>={count:number;items:T[];notice:string;columns:ColumnFilters};
type ScenarioSummary={count:number;high_by_region:Record<string,number>;bands:Record<string,number>;role:string;notice:string};
type TradeFilters={period:string;classification:string;flow:string;scope:string;partner_code:string};
const tf:TradeFilters={period:'',classification:'',flow:'',scope:'world',partner_code:''};
const initial:ScenarioInput={is_synthetic:true,product:'Demo product A',region:'Demo region A',available_units:120,avg_daily_demand:'20.00',lead_time_days:'10.00'};
const products=['Demo product A','Demo product B','Demo product C'],regions=['Demo region A','Demo region B','Demo region C'];
async function req<T>(token:string,path:string,options:RequestInit={}):Promise<T>{const r=await workspaceFetch(base+'/api/v1/watch'+path,{...options,headers:{...options.headers,Authorization:'Bearer '+token}});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:JSON.stringify(d.detail||'Request failed'));return d}
const post=(v:unknown)=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(v)});
export default function PharmaWatch({token,setToken,initialView}:{initialView:'Inventory'|'Trade';token:string;setToken:(s:string)=>void}){
 const {t}=useLocale();
 const [view,setView]=useState<'Inventory'|'Trade'|'Map'>(initialView);
 const [editing,setEditing]=useState(false);

 const [dims,setDims]=useState<Dimensions|null>(null),[trade,setTrade]=useState<Rows<Trade>|null>(null),[filters,setFilters]=useState<TradeFilters>(tf),[applied,setApplied]=useState<TradeFilters>(tf),[offset,setOffset]=useState(0),[tradeDetail,setTradeDetail]=useState<Trade|null>(null);
 const [compareFilter,setCompareFilter]=useState({classification:'',flow:'M',partner_code:'0',year_from:'2024',year_to:'2025'}),[comparison,setComparison]=useState<Compare|null>(null);
 const [summary,setSummary]=useState<ScenarioSummary|null>(null),[scenarios,setScenarios]=useState<Rows<Scenario>|null>(null),[risk,setRisk]=useState(''),[appliedRisk,setAppliedRisk]=useState(''),[scenarioOffset,setScenarioOffset]=useState(0),[scenario,setScenario]=useState<Scenario|null>(null);
 const [input,setInput]=useState<ScenarioInput>(initial),[ack,setAck]=useState(false),[requestId,setRequestId]=useState('');
 const [busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');
 const enabled=!!token&&!busy,role=dims?.role;
 function clear(){setView(initialView);setEditing(false);setDims(null);setTrade(null);setTradeDetail(null);setComparison(null);setSummary(null);setScenarios(null);setScenario(null);setRequestId('');setAck(false);setError('');setMessage('')}
 async function act(fn:()=>Promise<void>){setBusy(true);setError('');setMessage('');try{await fn()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 async function searchTrade(f:TradeFilters,start=0,columns:ColumnFilters=trade?.columns??{}){
   const p=new URLSearchParams({limit:'50',offset:String(start)});
   Object.entries(f).forEach(([k,v])=>{if(v)p.set(k,v)});
   setColumns(p,columns);
   const data=await req<Omit<Rows<Trade>,'columns'>>(token,'/trade/records?'+p);
   setTrade({...data,columns});setApplied(f);setOffset(start);setTradeDetail(null);
 }
 async function searchScenarios(band:string,start=0,columns:ColumnFilters=scenarios?.columns??{}){
   const p=new URLSearchParams({limit:'50',offset:String(start)});
   if(band)p.set('risk_band',band);
   setColumns(p,columns);
   const data=await req<Omit<Rows<Scenario>,'columns'>>(token,'/demo/scenarios?'+p);
   setScenarios({...data,columns});setAppliedRisk(band);setScenarioOffset(start);setScenario(null);
 }
 async function load(){const d=await req<Dimensions>(token,'/trade/dimensions');setDims(d);setFilters(tf);setComparison(null);const year=d.periods[0]||'2025';setCompareFilter({classification:d.classifications[0]||'',flow:d.flows.includes('M')?'M':d.flows[0]||'M',partner_code:String(d.partner_codes.includes(0)?0:d.partner_codes[0]??0),year_from:String(Number(year)-1),year_to:year});await searchTrade(tf,0,{});setSummary(await req<ScenarioSummary>(token,'/demo/summary'));setRisk('');await searchScenarios('',0,{})}
 async function compare(){setComparison(null);setComparison(await req<Compare>(token,'/trade/compare?'+new URLSearchParams(compareFilter)))}
 async function refreshScenarios(){setSummary(await req<ScenarioSummary>(token,'/demo/summary'));setRisk('');await searchScenarios('',0,{})}
 async function seed(){const d=await req<{created:number;existing:number}>(token,'/demo/seed',{method:'POST'});await refreshScenarios();setMessage('Synthetic scenarios: '+d.created+' created, '+d.existing+' already present.')}
 async function create(){const key=requestId||crypto.randomUUID();setRequestId(key);const d=await req<Scenario&{duplicate:boolean}>(token,'/demo/scenarios',post({...input,request_id:key}));await refreshScenarios();setScenario(await req<Scenario>(token,'/demo/scenarios/'+d.id));setRequestId('');setAck(false);setEditing(false);setMessage(d.duplicate?'Existing synthetic scenario loaded.':'Synthetic scenario saved.')}
 function update<K extends keyof ScenarioInput>(k:K,v:ScenarioInput[K]){setInput(x=>({...x,[k]:v}));setRequestId('')}
 const demo=useDemoLoad(()=>act(load));
 const canCreate=['DataAdmin','Analyst','Demo'].includes(role||'');
 return <div className="catalogue import-center intelligence">
 <WorkspaceGuide name="PharmaWatch" ready={!!(role&&scenarios)}/>
 <div className="page-heading"><div><h1>{t("PharmaWatch")}</h1><p>{t("Explore simulated inventory and compare annual trade records.")}</p></div>
   {canCreate&&<button className="btn editor-toggle" aria-expanded={editing} aria-controls="workspace-editor" onClick={()=>{setView('Inventory');setEditing(!editing)}}>
    {editing?<X size={16}/>:<Plus size={16}/>}{t(editing?'Cancel':'Run a simulated scenario')}
   </button>}
 </div>
 {!demo&&<form className="panel import-panel module-access" onSubmit={e=>{e.preventDefault();if(enabled)act(load)}}><label>{t("Role token")}<input type="password" autoComplete="off" value={token} disabled={busy} onChange={e=>{setToken(e.target.value);clear()}}/></label>
 <div className="import-actions"><button className="btn btn-primary" disabled={!enabled} type="submit">{t("Load supply workspace")}</button>{role&&<span>Access: {role}</span>}</div></form>}
 {error&&<div role="alert" className="notice notice-amber">{error}</div>}{message&&<p role="status">{message}</p>}{busy&&<p role="status">{t("Working…")}</p>}
 {dims&&<div className="module-tools">
  <div className="view-switch" role="group" aria-label="PharmaWatch">
   {(['Inventory','Trade','Map'] as const).map(v=>
    <button key={v} type="button" aria-pressed={view===v} onClick={()=>{setView(v);setEditing(false);setMessage('')}}>{t(v)}</button>)}
  </div>
  {view==='Inventory'&&role==='DataAdmin'&&<button className="btn btn-secondary" disabled={!enabled} onClick={()=>act(seed)}>{t("Load synthetic scenarios")}</button>}
 </div>}
 {view==='Map'&&dims&&<ChartCard title="Regional intelligence" sub="Geography only · regional indicators not supplied"><RegionMap/></ChartCard>}
 {view==='Trade'&&dims&&<>
 <div className="section-head"><div><h2>{t("Aggregate trade records")}</h2><p>Annual Uzbekistan HS 3004, USD value and net weight in kg</p></div><span className="pill pill-amber">{t(demo?'Synthetic data':'Unverified source')}</span></div>
 <div className="metric-grid three">{[['Reviewed source rows',dims.count],['World rows',dims.world_count],['Non-World rows',dims.non_world_count]].map(([k,v])=><div className="metric-card" key={String(k)}><div className="metric-sub">{k}</div><div className="metric-value">{v}</div></div>)}</div>
 <section className="panel import-panel queue-panel"><h3>{t("Trade evidence")}</h3><p>Rows are displayed individually. World totals and partner groups are never added; non-World codes may represent overlapping groups. Row counts are not totals of trade or medicines.</p>
 {dims.count===0&&<p>No reviewed trade records. In Import Center, upload the supplied Comtrade JSON, validate as DataAdmin, approve and promote for aggregate analysis as Reviewer. This does not verify the source.</p>}
 <form onSubmit={e=>{e.preventDefault();act(()=>searchTrade(filters))}}><fieldset disabled={!enabled}>
 <div className="import-fields">
 <label>{t("Period")}<select aria-label={t("Period")} value={filters.period} onChange={e=>setFilters(f=>({...f,period:e.target.value}))}><option value="">{t("All years")}</option>{dims.periods.map(y=><option key={y}>{y}</option>)}</select></label>
 <label>{t("Classification")}<select aria-label={t("Classification")} value={filters.classification} onChange={e=>setFilters(f=>({...f,classification:e.target.value}))}><option value="">{t("All classifications")}</option>{dims.classifications.map(c=><option key={c}>{c}</option>)}</select></label>
 <label>{t("Trade flow")}<select aria-label={t("Trade flow")} value={filters.flow} onChange={e=>setFilters(f=>({...f,flow:e.target.value}))}><option value="">{t("Both flows")}</option>{['M','X'].map(f=><option key={f} value={f}>{flow(f)}</option>)}</select></label>
 <label>{t("Partner scope")}<select aria-label={t("Partner scope")} value={filters.scope} onChange={e=>setFilters(f=>({...f,scope:e.target.value,partner_code:''}))}><option value="world">World only</option><option value="non_world">Non-World only</option><option value="all">All rows, separate</option></select></label>
 <label>{t("Partner code")}<select aria-label={t("Partner code")} value={filters.partner_code} onChange={e=>setFilters(f=>({...f,partner_code:e.target.value}))}><option value="">{t("All in scope")}</option>{dims.partner_codes.filter(c=>filters.scope==='all'||(filters.scope==='world'?c===0:c!==0)).map(c=><option value={c} key={c}>{c===0?'0 — World':c}</option>)}</select></label>
 </div><button className="btn btn-secondary" type="submit">{t("Filter trade records")}</button></fieldset></form>
 {trade&&<>
 <FilterTable results={trade} disabled={!enabled} filters={trade.columns} empty={!trade.count}
   onChange={columns=>act(()=>searchTrade(applied,0,columns))}
   columns={[
     {key:'period',label:'Period / flow',hint:'Year or flow'},
     {key:'partner',label:'Partner',hint:'Name, ISO or code'},
     {key:'classification',label:'Classification'},
     {key:'value',label:'Trade value (USD)',kind:'number'},
     {key:'weight',label:'Net weight (kg)',kind:'number'},
     {key:'reported',label:'Reporting flag',choices:['true','false']},
     {key:'evidence',label:'Evidence',kind:'action'}
   ]}>
   {trade.items.map(r=><tr key={r.batch_id+':'+r.ordinal}><td>{r.period} · {flow(r.flowCode)}</td><td>{r.partnerCode===0?'World (0)':text(r.partnerISO)+' ('+r.partnerCode+')'}<small>{text(r.partner_desc)}</small></td><td>{r.classificationCode}</td><td>{fmt(r.value_usd)}</td><td>{fmt(r.weight_kg)}</td><td>{r.isReported?'Reported flag true':'Reported flag false'}</td><td><button className="btn btn-secondary" disabled={!enabled} onClick={()=>setTradeDetail(r)}>{t("View trade evidence")}</button></td></tr>)}
 </FilterTable><div className="import-actions"><button className="btn btn-secondary" disabled={!enabled||offset===0} onClick={()=>act(()=>searchTrade(applied,offset-50))}>Previous trade</button><span>{trade.count?offset+1:0}–{Math.min(offset+50,trade.count)} of {trade.count}</span><button className="btn btn-secondary" disabled={!enabled||offset+50>=trade.count} onClick={()=>act(()=>searchTrade(applied,offset+50))}>Next trade</button></div></>}
 {tradeDetail&&<div tabIndex={-1} ref={focusEvidence} key={tradeDetail.batch_id+tradeDetail.ordinal}><h4>Source and provenance</h4><div className="catalogue-detail">{Object.entries(tradeDetail).map(([k,v])=><div key={k}><small>{k.replace(/_/g,' ')}</small><strong style={{overflowWrap:'anywhere'}}>{text(v)}</strong></div>)}</div><button className="btn btn-secondary" onClick={()=>setTradeDetail(null)}>{t("Close trade evidence")}</button></div>}
 </section>
 <section className="panel import-panel queue-panel"><h3>{t("Compare annual trade records")}</h3><p>Requires exactly one source row in each year with the same classification, flow and partner. No interpolation, conversion, sums or annualization.</p>
 <form onSubmit={e=>{e.preventDefault();act(compare)}}><fieldset disabled={!enabled||!dims.count}><div className="import-fields">
 <label>{t("Compare classification")}<select aria-label={t("Compare classification")} value={compareFilter.classification} onChange={e=>{setCompareFilter(f=>({...f,classification:e.target.value}));setComparison(null)}}>{dims.classifications.map(v=><option key={v}>{v}</option>)}</select></label>
 <label>{t("Compare flow")}<select aria-label={t("Compare flow")} value={compareFilter.flow} onChange={e=>{setCompareFilter(f=>({...f,flow:e.target.value}));setComparison(null)}}>{['M','X'].map(v=><option key={v} value={v}>{flow(v)}</option>)}</select></label>
 <label>{t("Compare partner")}<select aria-label={t("Compare partner")} value={compareFilter.partner_code} onChange={e=>{setCompareFilter(f=>({...f,partner_code:e.target.value}));setComparison(null)}}>{dims.partner_codes.map(v=><option key={v} value={v}>{v===0?'0 — World':v}</option>)}</select></label>
 <label>{t("From year")}<input type="number" min="2000" max="2099" step="1" required value={compareFilter.year_from} onChange={e=>{setCompareFilter(f=>({...f,year_from:e.target.value}));setComparison(null)}}/></label>
 <label>{t("To year")}<input type="number" min="2000" max="2099" step="1" required value={compareFilter.year_to} onChange={e=>{setCompareFilter(f=>({...f,year_to:e.target.value}));setComparison(null)}}/></label>
 </div><button className="btn btn-primary" type="submit" disabled={!compareFilter.classification||!compareFilter.year_from||!compareFilter.year_to}>{t("Compare years")}</button></fieldset></form>
 {comparison&&<><div className={'notice '+(comparison.status==='compared'?'notice-blue':'notice-amber')}><div><strong>{comparison.status==='compared'?'Arithmetic comparison only':'Comparison blocked'}</strong><p>{comparison.reason}</p></div></div>
 {comparison.status==='compared'&&<DetailTable
   key={[comparison.year_from,comparison.year_to,comparison.classification_code,comparison.flow,comparison.partner_code].join(':')}
   rows={Object.entries(comparison.metrics).map(([k,m])=>{
     const field=k as 'value_usd'|'weight_kg';
     return {...m,metric:k==='value_usd'?'Trade value (USD)':'Net weight (kg)',
       from:comparison.from_record?.[field]??null,to:comparison.to_record?.[field]??null};
   })} rowKey={r=>r.metric} columns={[
     {key:'metric',label:'Metric',value:r=>r.metric},
     {key:'from',label:String(comparison.year_from),kind:'number',value:r=>r.from,display:r=>fmt(r.from)},
     {key:'to',label:String(comparison.year_to),kind:'number',value:r=>r.to,display:r=>fmt(r.to)},
     {key:'delta',label:'Absolute change',kind:'number',value:r=>r.delta,display:r=>fmt(r.delta)+' '+r.unit},
     {key:'percent',label:'Percent change',kind:'number',value:r=>r.change_pct,display:r=>r.change_pct===null?r.percent_note:r.change_pct+'%'}
   ]}/>}
 <p>{comparison.rule_version} · {comparison.notice}</p>{[comparison.from_record,comparison.to_record].map((r,i)=>r&&<p key={i} className="catalogue-source">{r.period}: {r.filename} · {r.locator} · isReported: {String(r.isReported)} · estimated weight: {String(r.isNetWgtEstimated)} · SHA-256: {r.sha256}</p>)}</>}
 </section>
 </>}
 {view==='Inventory'&&summary&&<>
 {editing&&canCreate&&<section id="workspace-editor" className="panel import-panel editor-panel"><h3>{t("Run a simulated scenario")}</h3>
 <form onSubmit={e=>{e.preventDefault();act(create)}}><fieldset disabled={!enabled}><div className="import-fields">
 <label>{t("Simulated product")}<select aria-label={t("Simulated product")} value={input.product} onChange={e=>update('product',e.target.value)}>{products.map(v=><option key={v}>{v}</option>)}</select></label>
 <label>{t("Simulated region")}<select aria-label={t("Simulated region")} value={input.region} onChange={e=>update('region',e.target.value)}>{regions.map(v=><option key={v}>{v}</option>)}</select></label>
 <label>{t("Available units")}<input type="number" required min="0" max="1000000000" step="1" value={input.available_units} onChange={e=>update('available_units',Number(e.target.value))}/></label>
 <label>{t("Average daily demand")}<input inputMode="decimal" maxLength={12} required value={input.avg_daily_demand} onChange={e=>update('avg_daily_demand',e.target.value)}/></label>
 <label>{t("Lead time days")}<input inputMode="decimal" maxLength={7} required value={input.lead_time_days} onChange={e=>update('lead_time_days',e.target.value)}/></label>
 </div><label className="import-check"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/>{t("I confirm these are invented inventory inputs.")}</label><button type="submit" className="btn btn-primary" disabled={!ack}>{t("Calculate and save scenario")}</button></fieldset></form>
 </section>}
 <div className="intel-grid module-visuals">
  <ChartCard title="PharmaWatch scenario risk"><Donut groups={summary.bands} centerLabel="Scenarios"/></ChartCard>
  <ChartCard title="High-risk scenarios by region"><HorizontalBars groups={summary.high_by_region}/></ChartCard>
 </div>
 <section className="panel import-panel queue-panel inline-filters"><h3>{t("Saved synthetic scenarios")}</h3><form onSubmit={e=>{e.preventDefault();act(()=>searchScenarios(risk))}}><fieldset disabled={!enabled}><label>{t("Risk band")}<select aria-label={t("Risk band")} value={risk} onChange={e=>setRisk(e.target.value)}><option value="">{t("All bands")}</option>{['low','moderate','high'].map(v=><option key={v}>{v}</option>)}</select></label><button className="btn btn-secondary" type="submit">{t("Filter scenarios")}</button></fieldset></form>
 {scenarios&&<>
 <FilterTable results={scenarios} disabled={!enabled} filters={scenarios.columns} empty={!scenarios.count}
   onChange={columns=>act(()=>searchScenarios(appliedRisk,0,columns))}
   columns={[
     {key:'scenario',label:'Scenario',hint:'Product or region'},
     {key:'cover',label:'Days cover',kind:'number'},
     {key:'gap',label:'Gap days',kind:'number'},
     {key:'unmet',label:'Unmet units',kind:'number'},
     {key:'band',label:'Simulated band',choices:['low','moderate','high']},
     {key:'evidence',label:'Evidence',kind:'action'}
   ]}>
   {scenarios.items.map(r=><tr key={r.id}><td><strong>{r.input.product}</strong><small>{r.input.region}</small></td><td>{r.result.days_cover}</td><td>{r.result.projected_gap_days}</td><td>{fmt(r.result.projected_unmet_units)}</td><td>{r.risk_band}</td><td><button className="btn btn-secondary" disabled={!enabled} onClick={()=>act(async()=>setScenario(await req<Scenario>(token,'/demo/scenarios/'+r.id)))}>{t("Inspect scenario")}</button></td></tr>)}
 </FilterTable><div className="import-actions"><button className="btn btn-secondary" disabled={!enabled||scenarioOffset===0} onClick={()=>act(()=>searchScenarios(appliedRisk,scenarioOffset-50))}>Previous scenarios</button><span>{scenarios.count?scenarioOffset+1:0}–{Math.min(scenarioOffset+50,scenarios.count)} of {scenarios.count}</span><button className="btn btn-secondary" disabled={!enabled||scenarioOffset+50>=scenarios.count} onClick={()=>act(()=>searchScenarios(appliedRisk,scenarioOffset+50))}>Next scenarios</button></div></>}
 {scenario&&<div tabIndex={-1} ref={focusEvidence} key={scenario.id}><h4>Scenario evidence · synthetic</h4><div className="catalogue-detail">{Object.entries(scenario.input).map(([k,v])=><div key={k}><small>{k.replace(/_/g,' ')}</small><strong>{text(v)}</strong></div>)}</div>
 <div className="metric-grid three">{[['Days cover',scenario.result.days_cover],['Projected gap days',scenario.result.projected_gap_days],['Projected unmet units',scenario.result.projected_unmet_units]].map(([k,v])=><div key={k} className="metric-card"><div className="metric-sub">{k}</div><div className="metric-value">{fmt(v)}</div></div>)}</div><p>Simulated risk: <strong>{scenario.risk_band}</strong> · {scenario.result.rule_version}</p><h4>{t("Formula and assumptions")}</h4>{Object.entries(scenario.result.methodology).map(([k,v])=><p key={k}><strong>{k}: </strong>{v}</p>)}<ul>{scenario.result.assumptions.map(v=><li key={v}>{v}</li>)}</ul><p>{scenario.result.notice}</p><p className="catalogue-source">Input hash: {scenario.payload_sha256} · Saved {scenario.created_at} by {scenario.actor}</p><button className="btn btn-secondary" onClick={()=>setScenario(null)}>{t("Close scenario evidence")}</button></div>}
 </section>
 </>}
 </div>
}
