import {ReactNode,useId,useRef,useState} from 'react';
import {AreaChart,Area,BarChart,Bar,Cell,CartesianGrid,PieChart,Pie,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {ArrowUpRight,BarChart3,ChevronDown} from 'lucide-react';
import {gsap,useGSAP,prefersMotion} from '../animations/motion';
import {displayLabel,groupEntries,Groups,groupColors,integer,money,Overview,Series} from './model';
import {useLocale} from '../i18n';

const tickStyle={fill:'#7b899a',fontSize:11,fontWeight:500};
type Item={key:string;name:string;value:number;color:string};
export function ChartCard({title,sub,children,action,wide=false,className='',anchor}:{title:string;sub?:string;children:ReactNode;action?:()=>void;wide?:boolean;className?:string;anchor?:string}){
 const {t}=useLocale(); const ref=useRef<HTMLElement>(null);
 useGSAP((_context,contextSafe)=>{
  if(!prefersMotion())return;
  const elements=gsap.utils.selector(ref);
  if(!contextSafe)return;
  const reveal=contextSafe(()=>{
   const bars=elements('.recharts-bar-rectangle');
   if(bars.length)gsap.from(bars,{scaleY:.05,opacity:.4,transformOrigin:'50% 100%',duration:.65,stagger:.035,ease:'power2.out',clearProps:'opacity,transform'});
   const rings=elements('.recharts-pie-sector');
   if(rings.length)gsap.from(rings,{scale:.94,opacity:.15,duration:.6,stagger:.06,transformOrigin:'50% 50%',ease:'power2.out',clearProps:'opacity,transform'});
   const tracks=elements('.chart-fill,.quality-fill');
   if(tracks.length)gsap.from(tracks,{scaleX:0,transformOrigin:'left center',duration:.7,stagger:.07,ease:'power2.out',clearProps:'transform'});
   for(const line of elements('.recharts-area-curve')){
    if(!(line instanceof SVGPathElement))continue;
    const length=line.getTotalLength();if(length>0)gsap.fromTo(line,{strokeDasharray:length,strokeDashoffset:length},{strokeDashoffset:0,duration:.9,ease:'power2.out',clearProps:'strokeDasharray,strokeDashoffset'});
   }
  });
  gsap.delayedCall(.10,reveal);
 },{scope:ref});
 return <section ref={ref} id={anchor} tabIndex={anchor?-1:undefined} data-reveal className={'viz-card '+(wide?'viz-wide ':'')+className}><div className="viz-head"><div><h3>{t(title)}</h3>{sub&&<p>{t(sub)}</p>}</div>{action&&<button type="button" className="viz-link" onClick={action} aria-label={t('Open')+' '+t(title)}><ArrowUpRight size={18}/></button>}</div>{children}</section>
}
export function EmptyChart({message='No records available'}:{message?:string}){
 const {t}=useLocale();return <div className="viz-empty"><BarChart3 size={28}/><strong>{t(message)}</strong><span>{t('A missing value is not zero.')}</span></div>
}
function ChartData({items}:{items:Item[]}){const {t}=useLocale();return <details className="chart-data"><summary>{t('Chart data')} <ChevronDown size={12}/></summary><table><thead><tr><th>{t('Category')}</th><th>{t('Value')}</th></tr></thead><tbody>{items.map(d=><tr key={d.key}><td>{t(d.name)}</td><td>{integer(d.value)}</td></tr>)}</tbody></table></details>}
export function Donut({groups,centerLabel='Total'}:{groups:Groups;centerLabel?:string}){
 const {t}=useLocale();const [active,setActive]=useState<string|null>(null);
 const items=groupEntries(groups).filter(i=>i.value>0),total=items.reduce((s,i)=>s+i.value,0);
 const item=items.find(i=>i.key===active);
 return !items.length?<EmptyChart/>:<><div className="donut-layout"><div className="donut-canvas"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={items} dataKey="value" nameKey="name" innerRadius="68%" outerRadius="94%" startAngle={90} endAngle={-270} paddingAngle={2.5} stroke="none" isAnimationActive={false}>{items.map(i=><Cell key={i.key} fill={i.color} opacity={!active||active===i.key?1:.32}/>)}</Pie><Tooltip formatter={(v)=>[integer(Number(v)),t('Count')]} wrapperStyle={{outline:'none'}}/></PieChart></ResponsiveContainer><div className="donut-center"><strong>{integer(item?.value??total)}</strong><small>{t(item?.name||centerLabel)}</small></div></div><div className="donut-legend">{items.map(i=><button key={i.key} type="button" aria-pressed={active===i.key} onClick={()=>setActive(v=>v===i.key?null:i.key)}><i style={{background:i.color}}/><span>{t(i.name)}</span><b>{integer(i.value)}</b></button>)}</div></div><ChartData items={items}/></>
}
export function HorizontalBars({groups}:{groups:Groups}){
 const {t}=useLocale();
 const items=groupEntries(groups).filter(i=>i.value>0).sort((a,b)=>b.value-a.value);
 return !items.length?<EmptyChart/>:<><div className="bar-list">{items.map(i=><div className="bar-row" key={i.key}><div><span>{t(i.name)}</span><strong>{integer(i.value)}</strong></div><div className="bar-track-new"><div className="chart-fill" style={{width:(100*i.value/items[0].value)+'%',background:i.color}}/></div></div>)}</div><ChartData items={items}/></>
}
export function QualityChart({counts}:{counts:Groups|undefined}){
 const {t}=useLocale();
 if(!counts||!counts.rows)return <EmptyChart message="No eligible catalogue snapshot"/>;
 const total=counts.rows;
 const items=[['Pharm ID present','missing_pharm_id'],['Package ID present','missing_package_id'],['Effective date present','missing_effective_date'],['No structural errors','error_rows']].map(([name,key])=>({name,key,value:counts[key]===undefined?null:Math.max(0,total-counts[key])}));
 return <div className="quality-list">{items.map(i=>{const percentage=i.value===null?null:Math.min(100,i.value/total*100);return <div key={i.key} className="quality-row"><div><span>{t(i.name)}</span><strong>{percentage===null?'—':percentage.toFixed(1)+'%'}</strong></div><div className="quality-track"><div className="quality-fill" style={{width:(percentage??0)+'%',background:percentage===null?'#9baeb9':percentage>=95?'#108e86':percentage>=70?'#6275cc':'#e4a13b'}}/></div><small>{i.value===null?t('No records available'):integer(i.value)+' / '+integer(total)+' '+t('source rows')}</small></div>})}</div>
}
const sourceNames:Record<string,string>={'mpa-reference-prices':'MPA prices','state-register':'State Register','un-comtrade':'UN Comtrade'};
export function IngestionChart({rows}:{rows:Overview['ingestion']['by_source_status']}){
 const {t}=useLocale();const [countMode,setCountMode]=useState<'batches'|'row_count'>('batches');
 const statuses=Array.from(new Set(rows.map(r=>r.status))).sort();
 const grouped=Object.values(rows.reduce<Record<string,Record<string,number|string>>>((acc,r)=>{const g=acc[r.source_id]||(acc[r.source_id]={name:t(sourceNames[r.source_id]||r.source_id)});g[r.status]=Number(g[r.status]||0)+r[countMode];return acc},{}));
 const items=rows.map((r,i)=>({key:r.source_id+r.status+i,name:(sourceNames[r.source_id]||r.source_id)+' · '+displayLabel(r.status),value:r[countMode],color:groupColors[r.status]||'#8ba2b2'}));
 return !rows.length?<EmptyChart message="No imports yet."/>:<><div className="viz-segment" role="group" aria-label={t('Ingestion measure')}><button type="button" aria-pressed={countMode==='batches'} onClick={()=>setCountMode('batches')}>{t('Batches')}</button><button type="button" aria-pressed={countMode==='row_count'} onClick={()=>setCountMode('row_count')}>{t('Source rows')}</button></div><div className="chart-height small"><ResponsiveContainer width="100%" height="100%"><BarChart data={grouped} margin={{top:12,right:8,bottom:0,left:0}} barCategoryGap="30%"><CartesianGrid stroke="#e7edf2" vertical={false} strokeDasharray="4 4"/><XAxis dataKey="name" tick={tickStyle} axisLine={false} tickLine={false}/><YAxis tick={tickStyle} axisLine={false} tickLine={false} allowDecimals={false} width={35}/><Tooltip cursor={{fill:'#eff5f5'}} formatter={(v,n)=>[integer(Number(v)),t(displayLabel(String(n)))]}/>{statuses.map(s=><Bar key={s} dataKey={s} stackId="status" fill={groupColors[s]||'#8ba2b2'} radius={[3,3,0,0]} isAnimationActive={false}/>)}</BarChart></ResponsiveContainer></div><div className="chart-legend">{statuses.map(s=><span key={s}><i style={{background:groupColors[s]||'#8ba2b2'}}/>{t(displayLabel(s))}</span>)}</div><ChartData items={items}/></>
}
export function TradeChart({series,demo}:{series:Series[];demo:boolean}){
 const {t}=useLocale(); const id=useId().replace(/:/g,'');const [selected,setSelected]=useState(0);
 const available=series[selected]||series[0];
 const [measure,setMeasure]=useState<'value_usd'|'weight_kg'>('value_usd');
 if(!available||!available.points.length)return <EmptyChart message="No reviewed World aggregate."/>;
 const points=available.points.filter(p=>Number.isFinite(Number(p[measure]))).sort((a,b)=>Number(a.period)-Number(b.period));
 const max=points[points.length-1];const years=points.map(p=>Number(p.period)).filter(Number.isFinite);
 const first=Math.min(...years),last=Math.max(...years);
 // Missing years remain gaps, not interpolated or zero-filled.
 const yearIds=last-first<=100?Array.from({length:last-first+1},(_,i)=>String(first+i)):points.map(p=>p.period);
 const data=yearIds.map(period=>{const p=points.find(p=>p.period===period);return {period,value:p?Number(p[measure]):null}});
 const format=(n:number)=>measure==='value_usd'?money(n):new Intl.NumberFormat('en',{notation:'compact',maximumFractionDigits:2}).format(n)+' kg';
 return <><div className="trade-chart-top"><div><strong>{max?format(Number(max[measure])):'—'}</strong><small>{max?.period} · {t('World aggregate')} · {demo?t('Invented'):t('Independently unverified')}</small></div><div className="trade-controls"><label className="sr-only" htmlFor={'trade-scope-'+id}>{t('Trade series')}</label><select id={'trade-scope-'+id} value={selected} onChange={e=>setSelected(Number(e.target.value))}>{series.map((s,i)=><option value={i} key={s.classification+s.flow}>{s.classification} · {t(s.flow==='M'?'Imports':'Exports')}</option>)}</select><div className="viz-segment" role="group" aria-label={t('Trade measure')}><button type="button" aria-pressed={measure==='value_usd'} onClick={()=>setMeasure('value_usd')}>USD</button><button type="button" aria-pressed={measure==='weight_kg'} onClick={()=>setMeasure('weight_kg')}>kg</button></div></div></div>
 <div className="chart-height"><ResponsiveContainer width="100%" height="100%">{points.length===1?<BarChart data={data} margin={{top:18,right:15,left:5,bottom:0}}><CartesianGrid stroke="#e7edf2" vertical={false} strokeDasharray="4 4"/><XAxis dataKey="period" tick={tickStyle} axisLine={false} tickLine={false}/><YAxis tickFormatter={v=>format(Number(v))} tick={tickStyle} width={67} axisLine={false} tickLine={false}/><Tooltip formatter={v=>[format(Number(v)),t('World aggregate')]}/><Bar dataKey="value" fill="#7450d5" maxBarSize={95} radius={[6,6,0,0]} isAnimationActive={false}/></BarChart>:<AreaChart data={data} margin={{top:18,right:15,left:5,bottom:0}}><defs><linearGradient id={'trend-'+id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b6dec" stopOpacity={.32}/><stop offset="100%" stopColor="#8b6dec" stopOpacity={.015}/></linearGradient></defs><CartesianGrid stroke="#e7edf2" vertical={false} strokeDasharray="4 4"/><XAxis dataKey="period" tick={tickStyle} axisLine={false} tickLine={false}/><YAxis tickFormatter={v=>format(Number(v))} tick={tickStyle} width={67} axisLine={false} tickLine={false}/><Tooltip formatter={v=>[format(Number(v)),t('World aggregate')]}/><Area type="linear" dataKey="value" stroke="#7450d5" strokeWidth={3} fill={`url(#trend-${id})`} connectNulls={false} isAnimationActive={false} dot={{r:3.8,fill:'#fff',stroke:'#7450d5',strokeWidth:2.5}} activeDot={{r:6}}/></AreaChart>}</ResponsiveContainer></div>
 {points.length===1&&<p className="viz-footnote">{t('One period available; no trend or growth inferred.')}</p>}
 <details className="chart-data"><summary>{t('Chart data')} <ChevronDown size={12}/></summary><table><thead><tr><th>{t('Period')}</th><th>{measure==='value_usd'?'USD':'kg'}</th></tr></thead><tbody>{points.map(p=><tr key={p.period}><td>{p.period}</td><td>{p[measure]}</td></tr>)}</tbody></table></details></>
}
