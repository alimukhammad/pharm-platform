import gsap from 'gsap';
import {useGSAP} from '@gsap/react';
import {useRef} from 'react';

gsap.registerPlugin(useGSAP);
export {gsap,useGSAP};
export const prefersMotion = () => typeof window !== 'undefined' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Scoped and reversible. No default-hidden content or animation required to use controls. */
export function usePageMotion(key:string){
 const ref=useRef<HTMLDivElement>(null);
 useGSAP(()=>{
  if(!prefersMotion()||!ref.current)return;
  gsap.from(ref.current,{opacity:.72,y:9,duration:.3,ease:'power2.out',clearProps:'transform,opacity'});
 },{scope:ref,dependencies:[key],revertOnUpdate:true});
 return ref;
}
export function useDashboardMotion(revision:string){
 const ref=useRef<HTMLDivElement>(null);
 useGSAP(()=>{
  if(!prefersMotion())return;
  const q=gsap.utils.selector(ref);
  const targets=q('[data-reveal]');
  if(targets.length)gsap.from(targets,{opacity:.30,y:16,duration:.52,stagger:.055,ease:'power3.out',clearProps:'transform,opacity'});
 },{scope:ref,dependencies:[revision],revertOnUpdate:true});
 return ref;
}
