import {focusEvidence} from './animations/motion';
import {useDemoLoad, workspaceFetch} from './FullDemo';
import {ColumnFilters, DetailTable, FilterTable, setColumns} from './ColumnFilters';
import WorkspaceGuide from './WorkspaceGuide';
import {Plus, X} from 'lucide-react';
import {ChartCard,Donut,HorizontalBars} from './dashboard/Charts';
import {useLocale} from './i18n';
import { API_BASE } from './apiConfig';
import {useState} from 'react';

const base=API_BASE;
const lbl=(s:string)=>s.replace(/_/g,' ');
const money=(s:string|null|undefined,currency='UZS')=>s==null?'—':Number(s).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+' '+currency;
type Input={package_id:string;pharm_id:string;pack_quantity:number;observed_price:string;currency:string;price_basis:string;vat_included:boolean;observed_on:string;region:string;is_synthetic:boolean};
type Reference={reference_id:string;package_id:string;pharm_id:string;medicine:string;pack_quantity:number;currency:string;price_basis:string;vat_included:boolean;reference_price:string;valid_from:string;valid_to:string;source:string;data_class:string};
type Evaluation={rule_version:string;fixture_version:string;fixture_sha256:string;match_status:string;package_candidate_count:number;pharm_candidate_count:number;reference_snapshot:Reference|null;checks:{check:string;passed:boolean;reason:string}[];formula:string;price_comparison_performed:boolean;variance_amount:string|null;variance_pct:string|null;severity:string|null;outcome:string};
type RecordRow={id:string;request_key:string;payload_sha256:string;created_at:string;actor:string;outcome:string;review_status:string;data_class:string;observation:Input;evaluation:Evaluation;events?:{previous_status:string;new_status:string;actor:string;note:string;occurred_at:string}[];allowed_transitions?:string[]};
type Summary={count:number;groups:Record<string,Record<string,number>>;role:string};
type Rows={count:number;items:RecordRow[];columns:ColumnFilters};
const initial:Input={package_id:'DEMO-PACK-A',pharm_id:'DEMO-PHARM-A',pack_quantity:10,observed_price:'14500.00',currency:'UZS',price_basis:'retail_per_pack',vat_included:true,observed_on:'2026-12-15',region:'Demo region A',is_synthetic:true};
async function req<T>(token:string,path:string,options:RequestInit={}):Promise<T>{
 const res=await workspaceFetch(base+'/api/v1/guard/demo'+path,{...options,headers:{...options.headers,Authorization:'Bearer '+token}});
 const data=await res.json();if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail||'Request failed'));return data;
}
const post=(body:unknown)=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
export default function PharmaGuard({token,setToken}:{token:string;setToken:(s:string)=>void}){
 const {t}=useLocale();
 const [editing,setEditing]=useState(false);

 const [summary,setSummary]=useState<Summary|null>(null),[references,setReferences]=useState<Reference[]>([]),[rows,setRows]=useState<Rows|null>(null),[offset,setOffset]=useState(0);
 const [outcome,setOutcome]=useState(''),[reviewFilter,setReviewFilter]=useState(''),[applied,setApplied]=useState({outcome:'',review:''});
 const [form,setForm]=useState<Input>(initial),[confirmed,setConfirmed]=useState(false),[requestId,setRequestId]=useState('');
 const [detail,setDetail]=useState<RecordRow|null>(null),[decision,setDecision]=useState(''),[note,setNote]=useState(''),[ack,setAck]=useState(false);
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('');
 const enabled=!!token&&!busy,role=summary?.role;
 function clearDetail(){setDetail(null);setDecision('');setNote('');setAck(false)}
 function change<K extends keyof Input>(field:K,value:Input[K]){setForm(f=>({...f,[field]:value}));setRequestId('')}
 async function act(fn:()=>Promise<void>){setBusy(true);setError('');setMessage('');try{await fn()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 async function search(o:string,r:string,start=0,columns:ColumnFilters=rows?.columns??{}){
   const p=new URLSearchParams({limit:'50',offset:String(start)});
   if(o)p.set('outcome',o);
   if(r)p.set('review_status',r);
   setColumns(p,columns);
   const data=await req<Omit<Rows,'columns'>>(token,'/observations?'+p);
   setRows({...data,columns});setOffset(start);setApplied({outcome:o,review:r});
 }
 async function refresh(){setSummary(await req<Summary>(token,'/summary'));setReferences((await req<{items:Reference[]}>(token,'/references')).items);await search(applied.outcome,applied.review,offset)}
 async function load(){clearDetail();setOutcome('');setReviewFilter('');setSummary(await req<Summary>(token,'/summary'));setReferences((await req<{items:Reference[]}>(token,'/references')).items);await search('','',0,{})}
 async function seed(){const d=await req<{created:number;existing:number}>(token,'/seed',{method:'POST'});await load();setMessage('Synthetic fixtures: '+d.created+' created, '+d.existing+' already present.')}
 async function show(id:string){clearDetail();const d=await req<RecordRow>(token,'/observations/'+id);setDetail(d);setDecision(d.allowed_transitions?.[0]||'')}
 async function create(){const id=requestId||crypto.randomUUID();setRequestId(id);const d=await req<RecordRow&{duplicate:boolean}>(token,'/observations',post({...form,request_id:id}));await load();await show(d.id);setConfirmed(false);setRequestId('');setEditing(false);setMessage(d.duplicate?'Existing synthetic observation loaded.':'Synthetic observation saved and evaluated.')}
 async function review(){if(!detail)return;const id=detail.id;await req(token,'/observations/'+id+'/review',post({status:decision,expected_status:detail.review_status,note,acknowledge:ack}));await refresh();await show(id);setMessage('Synthetic review decision saved.')}
 function choose(refId:string){const r=references.find(x=>x.reference_id===refId);if(r){setForm(f=>({...f,package_id:r.package_id,pharm_id:r.pharm_id,pack_quantity:r.pack_quantity}));setRequestId('')}}
 const demo=useDemoLoad(()=>act(load));
 const canCreate=['DataAdmin','Analyst','Demo'].includes(role||'');
 return <div className="catalogue import-center intelligence">
 <WorkspaceGuide name="PharmaGuard" ready={!!(role&&rows)}/>
 <div className="page-heading"><div><h1>{t("PharmaGuard")}</h1><p>{t("Review price differences and inspect the evidence for each case.")}</p></div>
   {canCreate&&<button className="btn editor-toggle" aria-expanded={editing} aria-controls="workspace-editor" onClick={()=>{setEditing(!editing)}}>
    {editing?<X size={16}/>:<Plus size={16}/>}{t(editing?'Cancel':'New synthetic observation')}
   </button>}
 </div>
 {!demo&&<form className="panel import-panel module-access" onSubmit={e=>{e.preventDefault();if(enabled)act(load)}}><label>{t("Role token")}<input type="password" autoComplete="off" disabled={busy} value={token} onChange={e=>{setToken(e.target.value);setEditing(false);setSummary(null);setRows(null);setReferences([]);setOffset(0);setApplied({outcome:'',review:''});setRequestId('');clearDetail();setMessage('');setError('')}}/></label>
 <div className="import-actions"><button className="btn btn-secondary" disabled={!enabled} type="submit">{t("Load price workspace")}</button>{role&&<span>Access: {role}</span>}{role==='DataAdmin'&&<button className="btn btn-primary" disabled={!enabled} type="button" onClick={()=>act(seed)}>{t("Load synthetic examples")}</button>}</div>
 </form>}
 {error&&<div role="alert" className="notice notice-amber">{error}</div>}{message&&<p role="status">{message}</p>}{busy&&<p role="status">{t("Working…")}</p>}
 {editing&&canCreate&&<section id="workspace-editor" className="panel import-panel editor-panel"><h3>{t("New synthetic observation")}</h3><p>Choose a fixture or enter invented IDs beginning with DEMO-PACK- and DEMO-PHARM-. No actual pharmacy fields are accepted.</p>
 <form onSubmit={e=>{e.preventDefault();act(create)}}><fieldset disabled={!enabled}>
 <label>{t("Reference fixture")}<select aria-label={t("Reference fixture")} onChange={e=>choose(e.target.value)} defaultValue=""><option value="">Choose fixture to populate synthetic IDs</option>{references.map(r=><option key={r.reference_id} value={r.reference_id}>{r.reference_id} · {r.medicine} · {money(r.reference_price)}</option>)}</select></label>
 <div className="import-fields">
 <label>{t("Package ID")}<input required maxLength={60} pattern="DEMO-PACK-[A-Z0-9-]+" value={form.package_id} onChange={e=>change('package_id',e.target.value)}/></label>
 <label>{t("Pharm ID")}<input required maxLength={60} pattern="DEMO-PHARM-[A-Z0-9-]+" value={form.pharm_id} onChange={e=>change('pharm_id',e.target.value)}/></label>
 <label>{t("Quantity per pack")}<input required min="1" max="10000" type="number" step="1" value={form.pack_quantity} onChange={e=>change('pack_quantity',Number(e.target.value))}/></label>
 <label>{t("Observed price")}<input required inputMode="decimal" maxLength={15} value={form.observed_price} onChange={e=>change('observed_price',e.target.value)}/></label>
 <label>{t("Currency")}<select aria-label={t("Currency")} value={form.currency} onChange={e=>change('currency',e.target.value)}>{['UZS','USD','EUR','RUB'].map(c=><option key={c}>{c}</option>)}</select></label>
 <label>{t("Price basis")}<select aria-label={t("Price basis")} value={form.price_basis} onChange={e=>change('price_basis',e.target.value)}>{['retail_per_pack','retail_per_unit','wholesale_per_pack'].map(c=><option key={c} value={c}>{lbl(c)}</option>)}</select></label>
 <label>{t("Observation date")}<input type="date" required value={form.observed_on} onChange={e=>change('observed_on',e.target.value)}/></label>
 <label>{t("Simulated region")}<select aria-label={t("Simulated region")} value={form.region} onChange={e=>change('region',e.target.value)}>{['Demo region A','Demo region B','Demo region C'].map(c=><option key={c}>{c}</option>)}</select></label>
 <label className="import-check"><input type="checkbox" checked={form.vat_included} onChange={e=>change('vat_included',e.target.checked)}/>VAT included</label>
 </div><label className="import-check"><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>{t("I confirm this is an invented observation, not a real retail price.")}</label><button className="btn btn-primary" type="submit" disabled={!confirmed||!enabled}>{t("Evaluate and save observation")}</button></fieldset></form>
 </section>}
 {summary&&<>
 <div className="intel-grid module-visuals">
  <ChartCard title="PharmaGuard review outcomes"><Donut groups={summary.groups.outcome} centerLabel="Observations"/></ChartCard>
  <ChartCard title="Review status"><HorizontalBars groups={summary.groups.review_status}/></ChartCard>
 </div>
 <section className="panel import-panel queue-panel inline-filters"><h3>{t("Observation and review queue")}</h3><form onSubmit={e=>{e.preventDefault();act(async()=>{clearDetail();await search(outcome,reviewFilter)})}}><fieldset disabled={!enabled}><div className="import-fields"><label>{t("Outcome")}<select aria-label={t("Outcome")} value={outcome} onChange={e=>setOutcome(e.target.value)}><option value="">{t("All outcomes")}</option>{['review_candidate','no_exceedance','blocked'].map(s=><option key={s} value={s}>{lbl(s)}</option>)}</select></label><label>{t("Review status")}<select aria-label={t("Review status")} value={reviewFilter} onChange={e=>setReviewFilter(e.target.value)}><option value="">{t("All review statuses")}</option>{['needs_verification','assigned','dismissed','resolved','not_applicable'].map(s=><option key={s} value={s}>{lbl(s)}</option>)}</select></label></div><button className="btn btn-secondary" type="submit">{t("Filter observations")}</button></fieldset></form>
 {rows&&<>
 <FilterTable results={rows} disabled={!enabled} filters={rows.columns} empty={!rows.count}
   onChange={columns=>act(async()=>{clearDetail();await search(applied.outcome,applied.review,0,columns)})}
   columns={[
     {key:'observation',label:'Synthetic observation',hint:'Medicine, region or date'},
     {key:'observed',label:'Observed',kind:'number'},
     {key:'reference',label:'Reference',kind:'number'},
     {key:'variance',label:'Variance',kind:'number',hint:'Percentage'},
     {key:'outcome',label:'Outcome',choices:['review_candidate','no_exceedance','blocked']},
     {key:'review',label:'Review',choices:['needs_verification','assigned','dismissed','resolved','not_applicable']},
     {key:'evidence',label:'Evidence',kind:'action'}
   ]}>
   {rows.items.map(r=><tr key={r.id}><td><strong>{r.evaluation.reference_snapshot?.medicine||r.observation.package_id}</strong><small>{r.observation.region} · {r.observation.observed_on}</small></td><td>{money(r.observation.observed_price,r.observation.currency)}</td><td>{r.evaluation.price_comparison_performed?money(r.evaluation.reference_snapshot?.reference_price):'—'}</td><td>{r.evaluation.variance_pct===null?'Not compared':r.evaluation.variance_pct+'%'}</td><td><span className={'pill '+(r.outcome==='review_candidate'?'pill-amber':r.outcome==='blocked'?'pill-amber':'pill-teal')}>{lbl(r.outcome)}</span></td><td>{lbl(r.review_status)}</td><td><button className="btn btn-secondary" disabled={!enabled} onClick={()=>act(()=>show(r.id))}>{t("Inspect evidence")}</button></td></tr>)}
 </FilterTable>
 <div className="import-actions"><button className="btn btn-secondary" disabled={!enabled||offset===0} onClick={()=>act(async()=>{clearDetail();await search(applied.outcome,applied.review,offset-50)})}>{t("Previous")}</button><span>{rows.count?offset+1:0}–{Math.min(offset+50,rows.count)} of {rows.count.toLocaleString()}</span><button className="btn btn-secondary" disabled={!enabled||offset+50>=rows.count} onClick={()=>act(async()=>{clearDetail();await search(applied.outcome,applied.review,offset+50)})}>{t("Next")}</button></div></>}
 </section></>}
 {detail&&<section tabIndex={-1} ref={focusEvidence} className="panel import-panel evidence-panel"><div className="panel-head"><div><h3>{t("Observation evidence")}</h3><p>{lbl(detail.outcome)} · {lbl(detail.review_status)} · synthetic only</p></div><button className="btn btn-secondary" onClick={clearDetail} disabled={busy}>{t("Close evidence")}</button></div>
 <h4>Observed input</h4><div className="catalogue-detail">{Object.entries(detail.observation).map(([k,v])=><div key={k}><small>{lbl(k)}</small><strong>{String(v)}</strong></div>)}</div>
 <h4>Eligibility checks</h4><p>Match: {lbl(detail.evaluation.match_status)} · Package candidates: {detail.evaluation.package_candidate_count} · Pharm candidates: {detail.evaluation.pharm_candidate_count}</p>
 <DetailTable key={detail.id} rows={detail.evaluation.checks} rowKey={c=>c.check} columns={[
   {key:'check',label:'Check',value:c=>lbl(c.check)},
   {key:'result',label:'Result',choices:['Pass','Blocked'],value:c=>c.passed?'Pass':'Blocked'},
   {key:'reason',label:'Reason',value:c=>c.reason}
 ]}/>
 {detail.evaluation.price_comparison_performed?<><h4>Recorded calculation</h4><p>{detail.evaluation.formula}</p><p>({money(detail.observation.observed_price)} − {money(detail.evaluation.reference_snapshot?.reference_price)}) ÷ {money(detail.evaluation.reference_snapshot?.reference_price)} × 100 = <strong>{detail.evaluation.variance_pct}%</strong></p><p>Difference: {money(detail.evaluation.variance_amount)} · {detail.evaluation.severity?lbl(detail.evaluation.severity):'No exceedance'} · demo heuristic only</p></>:<div className="notice notice-amber"><strong>Price comparison blocked — no variance calculated</strong></div>}
 <h4>Source and rule evidence</h4><p>Rule: {detail.evaluation.rule_version} · Fixture: {detail.evaluation.fixture_version}</p><p className="catalogue-source">Fixture SHA-256: {detail.evaluation.fixture_sha256}</p><p className="catalogue-source">Input SHA-256: {detail.payload_sha256}</p>
 {detail.evaluation.reference_snapshot&&<details><summary>Stored synthetic reference snapshot</summary><div className="catalogue-detail">{Object.entries(detail.evaluation.reference_snapshot).map(([k,v])=><div key={k}><small>{lbl(k)}</small><strong>{String(v)}</strong></div>)}</div></details>}
 <h4>Review history</h4>{detail.events?.map((e,i)=><p key={i}><strong>{lbl(e.previous_status)} → {lbl(e.new_status)} · {e.actor}</strong> · {e.occurred_at}<br/>{e.note}</p>)}
 {(role==='Reviewer'||role==='Demo')&&!!detail.allowed_transitions?.length&&<><label>{t("Review decision")}<select aria-label={t("Review decision")} disabled={busy} value={decision} onChange={e=>setDecision(e.target.value)}>{detail.allowed_transitions.map(s=><option value={s} key={s}>{lbl(s)}</option>)}</select></label><label>{t("Review note")}<textarea disabled={busy} value={note} maxLength={1000} onChange={e=>setNote(e.target.value)}/></label><label className="import-check"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)} disabled={busy}/>{t("I acknowledge this is a synthetic example only, not a legal finding.")}</label><button disabled={!enabled||!decision||!ack||note.trim().length<10} className="btn btn-primary" onClick={()=>act(review)}>{t("Save synthetic review")}</button></>}
 </section>}
 </div>
}
