import {useDemoLoad, workspaceFetch} from './FullDemo';
import {useState,useEffect,useRef} from 'react';
import {API_BASE} from './apiConfig';
import {useLocale} from './i18n';
type Connector={source_id:string;mode:string;live_enabled:boolean;freshness:string;batches:number;failed:number;latest_received:string|null};
type Status={session_seconds?:number;status:string;schema:{current:boolean;applied:number;expected:number};process:{uptime_seconds:number;http_status_groups:Record<string,number>;latency_buckets:Record<string,number>};connectors:Connector[]};
export default function Operations({token,setToken}:{token:string;setToken:(v:string)=>void}){
 const {t}=useLocale();const [status,setStatus]=useState<Status|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const seq=useRef(0);
 useEffect(()=>{seq.current++;setStatus(null);setError('');setBusy(false)},[token]);
 useEffect(()=>()=>{seq.current++},[]);
 async function load(){
  const current=++seq.current;setBusy(true);setError('');setStatus(null);
  try{
   const r=await workspaceFetch(API_BASE+'/api/v1/operations/status',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
   if(!r.ok)throw Error(r.status===403?'DataAdmin required':r.status===401?'Invalid role token':'Operational status unavailable');
   const d=await r.json();if(seq.current===current)setStatus(d);
  }catch(e){if(seq.current===current)setError(e instanceof Error?e.message:'Operational status unavailable')}
  finally{if(seq.current===current)setBusy(false)}
 }
 const demo=useDemoLoad(load);
 return <section className="panel import-panel"><div className="panel-head"><div><h3>{t('Operational status')}</h3><p>{t(demo?'Only your temporary workspace is shown.':'Metrics reset on process restart. Only a DataAdmin token can load operational details.')}</p></div></div>
 {!demo&&<label>{t('Role token')}<input type="password" aria-label={t('Role token')} value={token} autoComplete="off" onChange={e=>setToken(e.target.value)}/></label>}
 <div className="import-actions"><button className="btn btn-secondary" disabled={!token||busy} onClick={load}>{t('Load operational status')}</button></div>
 {error&&<p role="alert">{t(error)}</p>}{busy&&<p role="status">{t('Loading…')}</p>}
 {status&&<><div className="metric-grid three"><div className="metric-card"><div>{t('Operational readiness')}</div><strong>{status.status} · {status.schema.applied}/{status.schema.expected}</strong></div>{demo?<div className="metric-card"><div>{t('Session seconds')}</div><strong>{status.session_seconds}</strong></div>:<><div className="metric-card"><div>{t('Uptime seconds')}</div><strong>{status.process.uptime_seconds}</strong></div><div className="metric-card"><div>HTTP 5xx</div><strong>{status.process.http_status_groups['5xx']||0}</strong></div></>}</div>
 <div className="table-wrap"><table><thead><tr><th>{t('Source')}</th><th>{t('Status')}</th><th>{t('Latest receipt')}</th><th>{t('Source freshness')}</th></tr></thead><tbody>{status.connectors.map(c=><tr key={c.source_id}><td>{c.source_id}</td><td>{t('Live fetching disabled')} · {c.batches} / {c.failed}</td><td>{c.latest_received||t('No source received')}</td><td>{t('Unknown — cadence unverified')}</td></tr>)}</tbody></table></div></>}
 </section>
}
