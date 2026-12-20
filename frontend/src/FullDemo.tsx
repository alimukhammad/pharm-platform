import {createContext, useContext, useEffect, useRef, useState, ReactNode} from 'react';
import {ArrowRight, FlaskConical, LogOut} from 'lucide-react';
import {useLocale} from './i18n';
import {API_BASE, PUBLIC_DEMO} from './apiConfig';
import type {Destination} from './App';
import './full-demo.css';

type Visit = {session:string; expires_in:number; destination?:Destination};
type Controls = {active:boolean; starting:boolean; start:(destination?:Destination)=>void; end:()=>void};
const DemoContext = createContext<Controls | null>(null);
export const useDemo = () => useContext(DemoContext)!;
const base = API_BASE + '/api/v1/demo';

function discard(session:string) {
  // A dropped connection still leaves the server's automatic expiry in place.
  void fetch(base+'/end', {method:'POST', headers:{Authorization:'Bearer '+session},keepalive:true}).catch(()=>{});
}

export function FullDemo({children}:{children:(session:string,destination?:Destination)=>ReactNode}) {
  const {t}=useLocale();
  const [visit,setVisit]=useState<Visit|null>(null);
  const [starting,setStarting]=useState(false);
  const [notice,setNotice]=useState('');

  async function start(destination?:Destination) {
    if (starting || visit) return;
    setStarting(true);
    setNotice('');
    try {
      const response=await fetch(base+'/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',signal:AbortSignal.timeout(100000)});
      if (response.status===429) {
        setNotice('All demos are in use. Please try again later.');
        return;
      }
      if (!response.ok) throw new Error();
      const data:Visit=await response.json();
      if (!data.session?.startsWith('demo.') || !(data.expires_in>0)) throw new Error();
      setVisit({...data,destination});
      window.scrollTo(0,0);
    } catch {
      setNotice('Could not start the demo. Check your connection and try again.');
    } finally {
      setStarting(false);
    }
  }

  function end() {
    if (visit) discard(visit.session);
    setVisit(null);
    window.scrollTo(0,0);
  }

  useEffect(()=>{
    if (!visit) return;
    const expire=()=>{
      setVisit(null);
      setNotice('Your demo has ended. Start again for a fresh workspace.');
    };
    const leave=()=>{discard(visit.session);setVisit(null)};
    const expired=(e:Event)=>{if ((e as CustomEvent).detail===visit.session) expire()};
    const timer=window.setTimeout(expire,visit.expires_in*1000);
    window.addEventListener('pagehide',leave);
    window.addEventListener('demoexpired',expired);
    return ()=>{
      window.clearTimeout(timer);
      window.removeEventListener('pagehide',leave);
      window.removeEventListener('demoexpired',expired);
    };
  },[visit]);

  return <DemoContext.Provider value={{active:!!visit,starting,start,end}}>
    {notice&&<div className="demo-message" role="status">{t(notice)}<button className="btn" onClick={()=>setNotice('')}>{t('Close')}</button></div>}
    {PUBLIC_DEMO&&starting&&<div className="demo-message" role="status">{t('Starting your demo. The first visit can take about a minute.')}</div>}
    {children(visit?.session||'',visit?.destination)}
  </DemoContext.Provider>;
}

export function DemoButton() {
  const {active,starting,start,end}=useDemo();
  const {t}=useLocale();
  if (location.protocol==='file:') return null;
  return active
    ? <button className="btn demo-switch" title={t("Exit demo")} onClick={end}><LogOut size={16}/>{t('Exit demo')}</button>
    : <button className="btn demo-switch" title={t(starting?'Starting demo…':'Try Full Demo')} disabled={starting} onClick={()=>start()}>
        <FlaskConical size={17}/>{t(starting?'Starting demo…':'Try Full Demo')}<ArrowRight size={16}/>
      </button>;
}

// A page mount in a visitor session replaces the private workspace's manual load.
// Defer one tick so StrictMode's discarded mount never starts an extra request.
export function useDemoLoad(load:()=>Promise<void>) {
  const {active}=useDemo();
  const current=useRef(load);
  current.current=load;
  useEffect(()=>{
    if (!active) return;
    const id=window.setTimeout(()=>void current.current(),0);
    return ()=>window.clearTimeout(id);
  },[active]);
  return active;
}

export async function workspaceFetch(url:string,options:RequestInit) {
  const response=await fetch(url,options);
  if (response.status===401) {
    const header=new Headers(options.headers).get('Authorization');
    if (header?.startsWith('Bearer demo.')) {
      window.dispatchEvent(new CustomEvent('demoexpired',{detail:header.slice(7)}));
    }
  }
  return response;
}
