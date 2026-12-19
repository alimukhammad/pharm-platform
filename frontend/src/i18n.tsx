import { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import translations from './translations.json';
export type Locale = 'en'|'uz'|'ru';
const dictionary: Record<string,{uz:string;ru:string}> = translations;
type Value={locale:Locale;setLocale:(locale:Locale)=>void;t:(key:string)=>string};
const Context=createContext<Value>({locale:'en',setLocale:()=>{},t:s=>s});
export function LocaleProvider({children}:{children:ReactNode}){
 const [locale,setLocale]=useState<Locale>(()=>{try{const v=localStorage.getItem('pharma.locale');return v==='uz'||v==='ru'?v:'en'}catch{return 'en'}});
 useEffect(()=>{document.documentElement.lang=locale;try{localStorage.setItem('pharma.locale',locale)}catch{}},[locale]);
 return <Context.Provider value={{locale,setLocale,t:key=>locale==='en'?key:dictionary[key]?.[locale]||key}}>{children}</Context.Provider>;
}
export const useLocale=()=>useContext(Context);
