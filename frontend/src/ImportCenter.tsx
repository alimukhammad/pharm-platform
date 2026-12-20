import {useDemoLoad, workspaceFetch} from './FullDemo';
import {useLocale} from './i18n';
import { API_BASE } from './apiConfig';
import {useState} from 'react';

const base=API_BASE;
type Batch={id:string;source_id:string;filename:string;sha256:string;uploaded_at:string;source_date:string|null;status:string;total:number;errors:number;warnings:number;promotion_eligible:boolean;audit?:{actor:string;action:string;note:string;occurred_at:string}[]};
type Row={ordinal:number;locator:string;kind:string;normalized:Record<string,unknown>;original:unknown;issues:{code:string;field:string;message:string;severity:string}[]};
type Trade=Record<string,unknown>;
async function request<T>(token:string,path:string,init:RequestInit={}):Promise<T>{
 const r=await workspaceFetch(base+'/api/v1/ingestion'+path,{...init,headers:{...init.headers,Authorization:'Bearer '+token}});
 const data=await r.json();
 if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail||'Request failed'));
 return data as T;
}
export function ReviewedTrade({token}:{token:string}){
 const {t}=useLocale();

 const [items,setItems]=useState<Trade[]>([]),[error,setError]=useState(''),[loaded,setLoaded]=useState(false);
 async function load(){setError('');setItems([]);setLoaded(false);try{setItems((await request<{items:Trade[]}>(token,'/promoted/trade')).items);setLoaded(true)}catch(e){setError(String(e))}}
 return <section className="panel import-panel"><h3>{t("Reviewed aggregate trade")}</h3><p>Separate from examples and inventory scenarios. Requires a role token from Import Center.</p><button className="btn btn-secondary" disabled={!token} onClick={load}>{t("Load reviewed trade")}</button>{error&&<p role="alert">{error}</p>}{loaded&&items.length===0&&<p>No promoted records.</p>}{items.length>0&&<div className="table-wrap"><table><thead><tr><th>{t("Period")}</th><th>Flow</th><th>Partner</th><th>Value (USD)</th><th>Weight (kg)</th><th>Source flags</th></tr></thead><tbody>{items.map((r,i)=><tr key={i}><td>{String(r.period)}</td><td>{String(r.flowCode)}</td><td>{String(r.partnerISO)}</td><td>{String(r.value_usd)}</td><td>{String(r.weight_kg)}</td><td>Reported: {String(r.isReported)} · Aggregate: {String(r.isAggregate)}<small>Batch {String(r.batch_id)}</small></td></tr>)}</tbody></table></div>}</section>
}
export default function ImportCenter({token,setToken}:{token:string;setToken:(value:string)=>void}){
 const {t}=useLocale();

 const [source,setSource]=useState('mpa-reference-prices'),[file,setFile]=useState<File|null>(null),[sourceDate,setSourceDate]=useState(''),[authorized,setAuthorized]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('');
 const [role,setRole]=useState(''),[batches,setBatches]=useState<Batch[]>([]),[selected,setSelected]=useState<Batch|null>(null),[rows,setRows]=useState<Row[]>([]),[offset,setOffset]=useState(0),[count,setCount]=useState(0),[issuesOnly,setIssuesOnly]=useState(false),[ack,setAck]=useState(false),[note,setNote]=useState('');
 const [expanded,setExpanded]=useState<number|null>(null);
 async function act(fn:()=>Promise<void>){setBusy(true);setError('');setMessage('');try{await fn()}catch(e){setError(e instanceof Error?e.message:String(e))}finally{setBusy(false)}}
 async function refresh(){const d=await request<{items:Batch[];role:string}>(token,'/batches');setRole(d.role);setBatches(d.items)}
 async function select(bid:string,start=0,only=issuesOnly){
  const b=await request<Batch>(token,'/batches/'+bid);
  setSelected(b);setRows([]);setCount(0);setOffset(start);setExpanded(null);
  if(['ExecutiveViewer','Analyst'].includes(role))return;
  const result=await request<{items:Row[];count:number}>(token,'/batches/'+bid+'/records?limit=50&offset='+start+'&issues_only='+only);
  setRows(result.items);setCount(result.count);
 }
 async function upload(){if(!file)return;const body=new FormData();body.append('source_id',source);body.append('file',file);body.append('authorized_use',String(authorized));if(sourceDate)body.append('source_date',sourceDate);const b=await request<Batch&{duplicate:boolean}>(token,'/batches',{method:'POST',body});await refresh();await select(b.id,0,false);setIssuesOnly(false);setMessage(b.duplicate?'Duplicate file: existing batch returned.':'Upload archived. Inspect validation results.')}
 async function transition(action:string){if(!selected)return;const id=selected.id;await request(token,'/batches/'+id+'/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({note,acknowledge:ack})});await refresh();await select(id,offset);setMessage('Batch action completed: '+action);setAck(false);setNote('')}
 const demo=useDemoLoad(()=>act(refresh));
 async function stageExample(){
   const r=await workspaceFetch(base+'/api/v1/demo/sample',{method:'POST',headers:{Authorization:'Bearer '+token}});
   if(!r.ok) throw Error(t('Could not stage sample.'));
   const batch:Batch=await r.json();
   await refresh();
   await select(batch.id,0,false);
   setIssuesOnly(false);
 }
 const enabled=Boolean(token)&&!busy;
 return <div className="import-center"><div className="page-heading"><div><h1>{t("Import Center")}</h1><p>Archive, inspect and review source uploads before they can enter intelligence modules.</p></div><button className="btn btn-secondary" disabled={!enabled} onClick={()=>act(refresh)}>{t("Refresh batches")}</button></div>
 {!demo&&<section className="panel import-panel"><h3>{t("Development access")}</h3><p>Use a configured DataAdmin or Reviewer token. Change tokens to perform different actions. Tokens stay in memory only. Refresh batches to establish access.</p>{role&&<p>Access: {role}</p>}<label>{t("Role token")}<input type="password" disabled={busy} value={token} onChange={e=>{setToken(e.target.value);setRole('');setSelected(null);setRows([]);setBatches([]);setCount(0);setNote('');setAck(false);setExpanded(null);setFile(null);setAuthorized(false);setError('');setMessage('')}} autoComplete="off"/></label></section>}
 {demo?<section className="panel import-panel"><h3>{t('Try sample import')}</h3><p>{t('Stage an invented trade file, validate it, then review and approve the batch. Personal uploads are disabled.')}</p><button className="btn btn-primary" disabled={!enabled||!role} onClick={()=>act(stageExample)}>{t('Stage sample file')}</button></section>:<section className="panel import-panel"><h3>{t("New source upload")}</h3><div className="import-fields"><label>{t("Source")}<select aria-label={t("Source")} value={source} onChange={e=>{setSource(e.target.value);setFile(null)}}><option value="mpa-reference-prices">MPA reference-price export</option><option value="state-register">State Register — provisional schema</option><option value="un-comtrade">UN Comtrade — annual HS 3004 JSON</option></select></label><label>{t("Source publication/export date (optional)")}<input type="date" value={sourceDate} onChange={e=>setSourceDate(e.target.value)}/></label><label>{t("File")}<input key={source+role} type="file" accept={source==='un-comtrade'?'.json':source==='state-register'?'.csv,.xlsx,.xlsm,.zip':'.csv,.xlsx,.xlsm'} onChange={e=>setFile(e.target.files?.[0]||null)}/></label></div><label className="import-check"><input type="checkbox" checked={authorized} onChange={e=>setAuthorized(e.target.checked)}/>{t("I am authorized to process this file; it contains no patient-level data.")}</label><button className="btn btn-primary" disabled={!enabled||(role!=='DataAdmin'&&role!=='Demo')||!file||!authorized} onClick={()=>act(upload)}>{busy?'Working…':'Archive & stage'}</button><p>Source date is not a price effective date. Medicine records are research candidates only.</p></section>}
 {error&&<div className="notice notice-amber" role="alert">{error}</div>}{message&&<p role="status">{message}</p>}
 <section className="panel import-panel"><h3>{t("Batch history")}</h3>{batches.length===0?<p>{demo?t('Loading…'):'No batches loaded. Enter a token and refresh.'}</p>:<div className="table-wrap"><table><thead><tr><th>{t("File")}</th><th>{t("Status")}</th><th>{t("Rows")}</th><th>Error rows</th><th>Warning rows</th><th>Uploaded</th><th>{t("Action")}</th></tr></thead><tbody>{batches.map(b=><tr key={b.id}><td><strong>{b.filename}</strong><small>{b.source_id}</small></td><td>{b.status}</td><td>{b.total}</td><td>{b.errors}</td><td>{b.warnings}</td><td>{b.uploaded_at.slice(0,10)}</td><td><button className="btn btn-secondary" disabled={!enabled} onClick={()=>act(()=>select(b.id,0))}>{t("Inspect")}</button></td></tr>)}</tbody></table></div>}</section>
 {selected&&<section className="panel import-panel"><h3>{selected.filename}</h3><p>Status: <strong>{selected.status}</strong> · {selected.total} source rows · {selected.errors} error rows · {selected.warnings} warning rows</p><p>SHA-256 <code>{selected.sha256}</code></p><p>Source publication/export date: {selected.source_date||'Unknown'} · uploaded {selected.uploaded_at}</p>
 {!['ExecutiveViewer','Analyst'].includes(role)&&<><div className="import-actions"><button className="btn btn-primary" disabled={!enabled||(role!=='DataAdmin'&&role!=='Demo')||selected.status!=='staged'} onClick={()=>act(()=>transition('validate'))}>{t("Confirm validation")}</button><button className="btn btn-secondary" disabled={!enabled||(role!=='Reviewer'&&role!=='Demo')||selected.status!=='validated'||selected.errors>0||!ack||note.trim().length<10} onClick={()=>act(()=>transition('approve'))}>{t("Approve for review")}</button><button className="btn btn-secondary" disabled={!enabled||(role!=='Reviewer'&&role!=='Demo')||!['staged','validated','approved'].includes(selected.status)||note.trim().length<3} onClick={()=>act(()=>transition('reject'))}>{t("Reject")}</button><button className="btn btn-primary" disabled={!enabled||(role!=='Reviewer'&&role!=='Demo')||selected.status!=='approved'||!selected.promotion_eligible} onClick={()=>act(()=>transition('promote'))}>{t("Promote aggregate trade")}</button></div>
 <label>{t("Reviewer note")}<textarea value={note} onChange={e=>setNote(e.target.value)} maxLength={1000}/></label><label className="import-check"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/>{t("I reviewed provenance, permitted use and validation warnings.")}</label>
 {!selected.promotion_eligible&&<p>Promotion blocked for this batch. Verify catalogue identity, dates and source mappings before future operational use.</p>}
 <label className="import-check"><input type="checkbox" checked={issuesOnly} onChange={e=>{setIssuesOnly(e.target.checked);act(()=>select(selected.id,0,e.target.checked))}}/>Only rows with issues</label>
 <div className="table-wrap"><table><thead><tr><th>Source row</th><th>Product / period</th><th>Pharm / partner</th><th>Package</th><th>Retail UZS / USD trade value</th><th>{t("Issues")}</th><th>{t("Evidence")}</th></tr></thead><tbody>{rows.map(r=><tr key={r.ordinal}><td>{r.locator}</td><td>{String(r.normalized.trade_name??r.normalized.period??'—')}</td><td>{String(r.normalized.pharm_id??r.normalized.partnerISO??'—')}</td><td>{String(r.normalized.package_id??'—')}</td><td>{String(r.normalized.retail_uzs_vat??r.normalized.max_retail_price??r.normalized.value_usd??'—')}</td><td>{r.issues.map(i=>i.code).join(', ')||'None'}</td><td><button className="btn btn-secondary" onClick={()=>setExpanded(expanded===r.ordinal?null:r.ordinal)}>{t("View")}</button></td></tr>)}</tbody></table></div>
 {expanded!==null&&<pre className="import-evidence">{JSON.stringify(rows.find(r=>r.ordinal===expanded),null,2)}</pre>}
 <div className="import-actions"><button className="btn btn-secondary" disabled={!enabled||offset===0} onClick={()=>act(()=>select(selected.id,Math.max(0,offset-50)))}>{t("Previous")}</button><span>{count?offset+1:0}–{Math.min(offset+50,count)} of {count}</span><button className="btn btn-secondary" disabled={!enabled||offset+50>=count} onClick={()=>act(()=>select(selected.id,offset+50))}>{t("Next")}</button></div>
 </>}<h3>{t("Audit history")}</h3>{selected.audit?.map((a,i)=><p key={i}><strong>{a.action}</strong> · {a.actor} · {a.occurred_at}<br/>{a.note}</p>)}</section>}
 </div>
}
