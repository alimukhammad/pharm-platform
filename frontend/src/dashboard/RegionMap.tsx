import {useMemo,useRef,useState} from 'react';
import {MapPin,Minus,Plus,RotateCcw,Globe2} from 'lucide-react';
import {gsap,useGSAP,prefersMotion} from '../animations/motion';
import {useLocale} from '../i18n';
import geometry from './data/uzb-adm1.json';

type Point=number[];
type Region={id:string;name:string;path:string;center:[number,number]};
const WIDTH=680,HEIGHT=365;
const regionNames:Record<string,[string,string,string]>={
 'UZ-AN':['Andijan','Andijon','Андижан'],'UZ-NG':['Namangan','Namangan','Наманган'],'UZ-FA':['Fergana','Farg‘ona','Фергана'],
 'UZ-QR':['Karakalpakstan','Qoraqalpog‘iston','Каракалпакстан'],'UZ-XO':['Khorezm','Xorazm','Хорезм'],'UZ-NW':['Navoi','Navoiy','Навои'],
 'UZ-SU':['Surkhandarya','Surxondaryo','Сурхандарья'],'UZ-SA':['Samarkand','Samarqand','Самарканд'],
 'UZ-TO':['Tashkent Region','Toshkent viloyati','Ташкентская обл.'],'UZ-SI':['Syrdarya','Sirdaryo','Сырдарья'],
 'UZ-JI':['Jizzakh','Jizzax','Джизак'],'UZ-BU':['Bukhara','Buxoro','Бухара'],'UZ-QA':['Kashkadarya','Qashqadaryo','Кашкадарья'],
 'UZ-TK':['Tashkent City','Toshkent shahri','Ташкент']};
function makeRegions():Region[]{
 const features=geometry.features.map(f=>({id:f.properties.shapeISO,name:f.properties.shapeName,
  polys:(f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates) as Point[][][]}));
 const points=features.flatMap(f=>f.polys.flatMap(p=>p.flat()));
 const lon=points.map(p=>p[0]),lat=points.map(p=>p[1]);const minX=Math.min(...lon),maxX=Math.max(...lon),minY=Math.min(...lat),maxY=Math.max(...lat);
 const cos=Math.cos(((minY+maxY)/2)*Math.PI/180);const scale=Math.min((WIDTH-30)/((maxX-minX)*cos),(HEIGHT-30)/(maxY-minY));
 function project(p:Point):[number,number]{return [15+(p[0]-minX)*cos*scale+(WIDTH-30-(maxX-minX)*cos*scale)/2,15+(maxY-p[1])*scale+(HEIGHT-30-(maxY-minY)*scale)/2]}
 return features.map(f=>{
  const rings=f.polys.flatMap(p=>p), projected=rings.flatMap(r=>r.map(project)),x=projected.map(p=>p[0]),y=projected.map(p=>p[1]);
  const path=rings.map(r=>r.map((p,j)=>{const [x,y]=project(p);return (j?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)}).join(' ')+' Z').join(' ');
  return {...f,path,center:[(Math.min(...x)+Math.max(...x))/2,(Math.min(...y)+Math.max(...y))/2]};
 });
}
const REGIONS=makeRegions();
export default function RegionMap({demo=false,compact=false}:{demo?:boolean;compact?:boolean}){
 const {t,locale}=useLocale(); const index=locale==='uz'?1:locale==='ru'?2:0; const name=(r:Region)=>regionNames[r.id]?.[index]||r.name;
 const [selected,setSelected]=useState('UZ-TK'),[zoom,setZoom]=useState(1),[hover,setHover]=useState<string|null>(null);
 const svg=useRef<SVGSVGElement>(null),root=useRef<HTMLDivElement>(null);
 const current=REGIONS.find(r=>r.id===(hover||selected))||REGIONS[0];
 const focused=REGIONS.find(r=>r.id===selected)||REGIONS[0];
 const view=useMemo(()=>{
  const w=WIDTH/zoom,h=HEIGHT/zoom; const x=Math.max(0,Math.min(WIDTH-w,focused.center[0]-w/2));const y=Math.max(0,Math.min(HEIGHT-h,focused.center[1]-h/2));return [x,y,w,h].join(' ');
 },[zoom,focused]);
 useGSAP(()=>{
  if(!prefersMotion())return;
  gsap.from('[data-map-region]',{opacity:.25,duration:.5,stagger:.022,ease:'power2.out',clearProps:'opacity'});
 },{scope:root,dependencies:[demo],revertOnUpdate:true});
 useGSAP(()=>{
  if(svg.current)gsap.to(svg.current,{attr:{viewBox:view},duration:prefersMotion() ? .38 : 0,ease:'power2.out',overwrite:'auto'});
 },{scope:root,dependencies:[view],revertOnUpdate:false});
 function choose(id:string){setSelected(id);setHover(null)}
 return <div className={'regional-map '+(compact?'regional-map-compact':'')} ref={root}>
   <div className="map-toolbar"><div className="map-toolbar-label"><Globe2 size={15}/><span>{t('Uzbekistan · 14 administrative areas')}</span></div><div className="map-controls"><button type="button" aria-label={t('Zoom out')} disabled={zoom<=1} onClick={()=>setZoom(v=>Math.max(1,v-.25))}><Minus size={16}/></button><button type="button" aria-label={t('Zoom in')} disabled={zoom>=2} onClick={()=>setZoom(v=>Math.min(2,v+.25))}><Plus size={16}/></button><button type="button" aria-label={t('Reset map')} onClick={()=>{setZoom(1);choose('UZ-TK')}}><RotateCcw size={15}/></button></div></div>
   <div className="map-stage"><svg ref={svg} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="group" aria-label={t('Interactive Uzbekistan map')}>
     <defs><pattern id={compact?'map-grid-compact':'map-grid'} width="25" height="25" patternUnits="userSpaceOnUse"><path d="M25 0 L0 0 0 25" fill="none" stroke="#d9ccef" strokeOpacity=".33" strokeWidth=".65"/></pattern></defs>
     <rect width={WIDTH} height={HEIGHT} fill={`url(#${compact?'map-grid-compact':'map-grid'})`}/>
     {REGIONS.map(r=><path key={r.id} data-map-region={r.id} d={r.path} fillRule="evenodd" fill={selected===r.id?'#8256de':'#d0c4ec'} stroke={selected===r.id?'#42277c':'#faf8ff'} strokeWidth={selected===r.id?2.7:1.15} vectorEffect="non-scaling-stroke" className={selected===r.id?'map-path selected':'map-path'} role="button" tabIndex={0} aria-label={name(r)} aria-pressed={selected===r.id} onClick={()=>choose(r.id)} onMouseEnter={()=>setHover(r.id)} onMouseLeave={()=>setHover(null)} onFocus={()=>setHover(r.id)} onBlur={()=>setHover(null)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(r.id)}}}><title>{name(r)} — {t('No regional evidence')}</title></path>)}
     <circle cx={focused.center[0]} cy={focused.center[1]} r="4.1" fill="#fff" stroke="#42277c" strokeWidth="2" pointerEvents="none"/>
   </svg></div>
   <div className="map-details" aria-live="polite"><div className="map-region-icon"><MapPin size={17}/></div><div><span>{name(current)}</span><small>{t('No regional evidence')}</small></div><strong>{t('Unknown')}</strong></div>
   <div className="map-bottom"><label>{t('Select region')}<select aria-label={t('Select region')} value={selected} onChange={e=>choose(e.target.value)}>{[...REGIONS].sort((a,b)=>name(a).localeCompare(name(b))).map(r=><option value={r.id} key={r.id}>{name(r)}</option>)}</select></label><div className="map-legend"><i/> {t('No regional evidence')}</div></div>
   <small className="map-credit">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> · <a href="https://www.geoboundaries.org/api/current/gbOpen/UZB/ADM1/" target="_blank" rel="noreferrer">geoBoundaries ADM1 (2017)</a> · <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noreferrer">ODbL</a></small>
 </div>
}
