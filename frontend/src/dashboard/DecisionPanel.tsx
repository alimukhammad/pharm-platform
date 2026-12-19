import {useEffect,useRef,useState} from 'react';
import {AlertCircle,ArrowDownRight,ArrowRight,Info,ClipboardCheck,Database,Globe2,ShieldCheck} from 'lucide-react';
import {gsap,useGSAP,prefersMotion} from '../animations/motion';
import {useLocale} from '../i18n';
import {integer,Overview} from './model';

type Target='Medicine Catalogue'|'Reconciliation'|'PharmaWatch'|'Import Center';
type Decision={key:string,title:string,status:string,tone:'attention'|'context'|'unknown',value:string,unit:string,why:string,next:string,target:Target,anchor:string,icon:typeof Database};
export default function DecisionPanel({data,demo,navigate}:{data:Overview;demo:boolean;navigate:(p:Target)=>void}){
 const {t}=useLocale();
 const [selected,setSelected]=useState('price');
 const detailRef=useRef<HTMLDivElement>(null);
 const c=data.catalogue.latest?.counts;
 const r=data.reconciliation.latest?.groups.match_status;
 const missing=c?.missing_effective_date;
 const unresolved=r?Object.entries(r).filter(([k])=>k==='ambiguous'||k==='unmatched').reduce((n,[,v])=>n+v,0):null;
 const decisions:Decision[]=[
  {key:'price',title:'Price monitoring',status:'Operational comparison blocked',tone:'attention',
   value:unresolved===null?'—':integer(unresolved),unit:'Ambiguous or unmatched research rows',
   why:'Price comparisons require exact medicine and pack identity, effective dates and authorized observed prices.',
   next:r?'Review ambiguous and unmatched research candidates.':'Import eligible registry evidence, then reconcile medicine and pack identities.',
   target:r?'Reconciliation':'Import Center',anchor:'reconciliation-evidence',icon:ShieldCheck},
  {key:'supply',title:'Supply resilience',status:data.trade.world_count?'Aggregate evidence only':'Trade evidence unavailable',tone:data.trade.world_count?'context':'unknown',
   value:integer(data.trade.world_count),unit:'Annual World trade records',
   why:'National trade records describe imports and exports, not individual medicine availability or regional stock.',
   next:data.trade.world_count?'Inspect annual trade by classification and measure; request authorized regional stock and demand.':'Import a reviewed annual World trade record and request authorized stock and demand data.',
   target:data.trade.world_count?'PharmaWatch':'Import Center',anchor:'trade-evidence',icon:Globe2},
  {key:'quality',title:'Evidence quality',status:!c?'Catalogue unavailable':missing===undefined?'Effective dates unknown':missing>0?'Source dates need review':'Date completeness only',tone:!c||missing===undefined?'unknown':missing>0?'attention':'context',
   value:missing===undefined?'—':integer(missing),unit:'Source rows without effective date',
   why:'An absent price effective date prevents a valid date-specific comparison; a publication date is not a substitute.',
   next:c?'Inspect the latest catalogue snapshot and correct or verify source fields.':'Import and index an eligible reference-price file with source provenance.',
   target:c?'Medicine Catalogue':'Import Center',anchor:'quality-evidence',icon:ClipboardCheck}
 ];
 const active=decisions.find(i=>i.key===selected)??decisions[0];
 useEffect(()=>{setSelected('price')},[demo]);
 useGSAP(()=>{if(prefersMotion()&&detailRef.current)gsap.from(detailRef.current,{opacity:.55,y:5,duration:.28,ease:'power2.out',clearProps:'opacity,transform'})},{scope:detailRef,dependencies:[selected,demo],revertOnUpdate:true});
 function action(){if(!demo){navigate(active.target);return}const target=document.getElementById(active.anchor);target?.scrollIntoView({behavior:prefersMotion()?'smooth':'instant',block:'start'});target?.focus({preventScroll:true})}
 return <section className="decision-panel" aria-labelledby="decisions-heading">
  <div className="decision-heading" data-reveal><div><h2 id="decisions-heading">{t('Decision priorities')}</h2><p>{t(demo?'Illustrative workflow · select a question to explore evidence.':'Select a question to inspect evidence and its next review step.')}</p></div><span className="decision-class"><Database size={13}/>{t(demo?'Simulated evidence':'Workspace evidence')}</span></div>
  <div className="decision-grid" role="group" aria-label={t('Decision priorities')}>
  {decisions.map(item=><button type="button" key={item.key} data-reveal className={'decision-choice '+(selected===item.key?'is-selected':'')} aria-pressed={selected===item.key} onClick={()=>setSelected(item.key)}><div className="decision-icon"><item.icon size={19}/></div><span className="decision-name">{t(item.title)}</span><div className={'decision-state '+item.tone}>{item.tone==='attention'?<AlertCircle size={13}/>:item.tone==='context'?<Info size={13}/>:<AlertCircle size={13}/>}<span>{t(item.status)}</span></div><strong>{item.value}</strong><small>{t(item.unit)}</small><ArrowRight className="decision-arrow" size={15}/></button>)}
  </div>
  <div className="decision-detail" ref={detailRef} aria-live="polite" data-testid="decision-detail"><div><span className="decision-micro">{t('Why it matters')}</span><p>{t(active.why)}</p></div><div><span className="decision-micro">{t('Recommended next step')}</span><p>{t(active.next)}</p></div><button className="decision-cta" type="button" onClick={action}>{t(demo?'Explore chart evidence':'Open evidence workspace')}{demo?<ArrowDownRight size={16}/>:<ArrowRight size={16}/>}</button></div>
 </section>
}
