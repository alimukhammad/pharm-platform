import gsap from 'gsap';
import {useGSAP} from '@gsap/react';
import {useRef} from 'react';

gsap.registerPlugin(useGSAP);
export {gsap,useGSAP};
export const prefersMotion = () => typeof window !== 'undefined' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const edgeDelay = (index:number,count:number) => .15*Math.min(index,count-1-index);
function riseFromEdges(items:HTMLElement[], delay=0){
 return gsap.from(items,{
  opacity:0,y:50,duration:.48,ease:'power3.out',delay,
  stagger:(index:number)=>edgeDelay(index,items.length),
  clearProps:'transform,opacity'
 });
}

// Move a whole panel together, but stagger the individual cards within a grid.
const grids='.decision-grid,.intel-kpi-grid,.intel-grid,.metric-grid,.executive-pair';
const pageRows=':is(.page-surface,.import-center) > :is(.page-heading,.section-head,.notice:not([role]),.panel), .metric-grid, .intel-grid';

function revealRows(root:HTMLElement,rows:HTMLElement[],watchPage=false){
 const pending=new Map<Element,gsap.core.Tween>();
 const observer=new IntersectionObserver(entries=>{
  for(const entry of entries){
   if(!entry.isIntersecting)continue;
   observer.unobserve(entry.target);
   pending.get(entry.target)?.play();
  }
 },{rootMargin:'0px 0px 50px'});

 function add(batch:HTMLElement[]){
  batch.forEach((row,index)=>{
   if(row.contains(document.activeElement)||pending.has(row))return;
   const items=row.matches(grids) ? Array.from(row.querySelectorAll<HTMLElement>(':scope > *')) : [row];
   if(!items.length)return;
   const delay=watchPage ? Math.min(edgeDelay(index,batch.length),.3) : Math.min(index*.045,.18);
   const tween=riseFromEdges(items,delay).pause();
   tween.eventCallback('onComplete',()=>pending.delete(row));
   pending.set(row,tween);
   observer.observe(row);
  });
 }
 add(rows);

 // Only newly mounted sections enter. Editing a field or replacing table rows
 // must never replay the containing form or animate individual cells.
 const changes=new MutationObserver(records=>{
  const added:HTMLElement[]=[];
  for(const record of records){
   for(const node of Array.from(record.addedNodes)){
    if(node instanceof HTMLElement && node.matches(pageRows))added.push(node);
   }
  }
  for(const [row,tween] of pending){
   if(root.contains(row))continue;
   observer.unobserve(row);
   tween.revert();
   pending.delete(row);
  }
  add(added);
 });
 if(watchPage)changes.observe(root,{childList:true,subtree:true});

 function revealFocused(event:FocusEvent){
  // A pointer press focuses the control before mouseup. Moving the panel at
  // that instant can move the button out from under the pointer and lose the click.
  const target=event.target;
  if(!(target instanceof HTMLElement)||target.matches(':active')||!target.matches(':focus-visible'))return;
  for(const [row,tween] of pending){
   if(row.contains(target)){
    observer.unobserve(row);
    tween.progress(1);
   }
  }
 }
 root.addEventListener('focusin',revealFocused);
 return ()=>{
  changes.disconnect();
  observer.disconnect();
  root.removeEventListener('focusin',revealFocused);
  for(const tween of pending.values())tween.revert();
  pending.clear();
 };
}

export function usePageMotion(key:string){
 const ref=useRef<HTMLDivElement>(null);
 useGSAP(()=>{
  const root=ref.current;
  if(!root||!prefersMotion())return;
  if(key==='Overview'){
   // Keep the access controls stationary when only the workspace data changes.
   riseFromEdges(Array.from(root.querySelectorAll<HTMLElement>('.intel-hero > div')));
   return;
  }
  return revealRows(root,Array.from(root.querySelectorAll<HTMLElement>(pageRows)),true);
 },{scope:ref,dependencies:[key],revertOnUpdate:true});
 return ref;
}

export function useDashboardMotion(revision?:string){
 const ref=useRef<HTMLDivElement>(null);
 useGSAP(()=>{
  const root=ref.current;
  if(!root||!prefersMotion())return;
  const rows=new Set<HTMLElement>();
  root.querySelectorAll<HTMLElement>(
   '[data-reveal], .intel-evidence > .metric-grid, .intel-evidence > .panel, .executive-pair'
  ).forEach(card=>{
   const parent=card.parentElement;
   rows.add(parent?.matches(grids) ? parent : card);
  });
  return revealRows(root,Array.from(rows));
 },{scope:ref,dependencies:[revision],revertOnUpdate:true});
 return ref;
}

// Evidence follows a long table. Bring the selection into view when it opens.
export function focusEvidence(panel:HTMLElement|null){
 if (!panel) return;
 panel.focus({preventScroll:true});
 panel.scrollIntoView({block:'start'});
}
