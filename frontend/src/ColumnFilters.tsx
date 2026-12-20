import {ReactNode, useId, useLayoutEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import {Filter, X} from 'lucide-react';
import {useLocale} from './i18n';
import './column-filters.css';

export type ColumnFilters = Record<string,string[]>;
type Column = {
  key:string;
  label:string;
  kind?:'number'|'text'|'action';
  choices?:readonly string[];
  hint?:string;
};
const textOps = {contains:'Contains',excludes:'Does not contain',eq:'Equals',starts:'Starts with',ends:'Ends with'};
const numberOps = {eq:'Equals',ne:'Not equal',lt:'Less than',lte:'Less than or equal',gt:'Greater than',gte:'Greater than or equal',between:'In range',blank:'Blank',filled:'Not blank'};
const operators = {...textOps,...numberOps};
const pretty = (value:string) => value.replace(/_/g,' ').replace(/^./,s=>s.toUpperCase());

export function setColumns(params:URLSearchParams,filters:ColumnFilters){
  if(Object.keys(filters).length) params.set('columns',JSON.stringify(filters));
}

function Menu({column,filter,anchor,apply,close}:{
  column:Column;filter?:string[];anchor:HTMLElement;apply:(value?:string[])=>void;close:()=>void;
}){
  const {t}=useLocale();
  const title=useId();
  const dialog=useRef<HTMLDialogElement>(null);
  const numeric=column.kind==='number';
  const [op,setOp]=useState(filter?.[0]??(numeric?'eq':'contains'));
  const [one,setOne]=useState(filter?.[1]??'');
  const [two,setTwo]=useState(filter?.[2]??'');
  const [selected,setSelected]=useState(filter?.slice(1)??[]);
  const [error,setError]=useState('');
  useLayoutEffect(()=>{
    const el=dialog.current!;
    el.showModal();
    function place(){
      const box=anchor.getBoundingClientRect();
      const {innerHeight:h,innerWidth:w}=window;
      const top=box.bottom+6;
      const y=top+el.offsetHeight<=h-10 ? top : box.top-el.offsetHeight-6;
      el.style.top=Math.max(10,Math.min(y,h-el.offsetHeight-10))+'px';
      el.style.left=Math.max(10,Math.min(box.right-el.offsetWidth,w-el.offsetWidth-10))+'px';
    }
    place();
    const resize=new ResizeObserver(place);
    resize.observe(el);
    window.addEventListener('resize',place);
    window.addEventListener('scroll',place,true);
    el.querySelector<HTMLElement>('input:not([type=checkbox]),select,input[type=checkbox]')?.focus({preventScroll:true});
    return ()=>{
      resize.disconnect();
      window.removeEventListener('resize',place);
      window.removeEventListener('scroll',place,true);
      el.close();
    };
  },[anchor]);

  function submit(){
    if(column.choices){
      return apply(selected.length===column.choices.length ? undefined : ['in',...selected]);
    }
    if(op==='blank'||op==='filled')return apply([op]);
    const values=(op==='between'?[one,two]:[one]).map(v=>v.trim());
    if(values.every(v=>!v))return apply();
    if(numeric){
      if(values.some(v=>! /^-?\d{1,24}(?:\.\d{1,12})?$/.test(v)))return setError(t('Enter a valid number.'));
      if(op==='between' && Number(values[0])>Number(values[1]))return setError(t('Minimum must not exceed maximum.'));
    }
    apply([op,...values]);
  }
  return createPortal(
    <dialog className="column-menu" ref={dialog} aria-labelledby={title}
      onCancel={close} onClick={e=>{
        if(e.target!==dialog.current)return;
        const rect=e.currentTarget.getBoundingClientRect();
        if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)close();
      }}>
      <form onSubmit={e=>{e.preventDefault();submit()}} onChange={()=>setError('')}>
        <div className="filter-title"><strong id={title}>{t(column.label)}</strong>
          <button type="button" aria-label={t('Close')} onClick={close}><X size={16}/></button>
        </div>
        {column.choices ? <div className="filter-values">
          {column.choices.map(choice=><label key={choice}>
            <input type="checkbox" checked={selected.includes(choice)}
              onChange={e=>setSelected(e.target.checked?[...selected,choice]:selected.filter(v=>v!==choice))}/>
            {t(pretty(choice))}
          </label>)}
        </div> : <>
          <select aria-label={t('Condition')} value={op} onChange={e=>setOp(e.target.value)}>
            {Object.entries(numeric?numberOps:textOps).map(([value,label])=><option key={value} value={value}>{t(label)}</option>)}
          </select>
          {op!=='blank'&&op!=='filled'&&<>
            <input aria-label={t(op==='between'?'Minimum':'Filter value')} maxLength={numeric?38:100}
              placeholder={t(op==='between'?'Minimum':column.hint??'Filter value')}
              inputMode={numeric?'decimal':'text'} value={one} onChange={e=>setOne(e.target.value)}/>
            {op==='between'&&<input aria-label={t('Maximum')} maxLength={38} placeholder={t('Maximum')}
              inputMode="decimal" value={two} onChange={e=>setTwo(e.target.value)}/>}
          </>}
        </>}
        {error&&<span role="alert">{error}</span>}
        <div className="filter-actions">
          <button type="button" onClick={()=>apply()}>{t('Clear')}</button>
          <button type="submit" disabled={!!column.choices&&!selected.length}>{t('Apply')}</button>
        </div>
      </form>
    </dialog>,document.body);
}

// Keep the start of the next result page visible inside the scrolling table.
export function FilterTable({columns,filters,onChange,disabled,empty,children,results}:{
  columns:Column[];filters:ColumnFilters;onChange:(filters:ColumnFilters)=>void;
  disabled?:boolean;empty:boolean;children:ReactNode;results?:object;
}){
  const {t}=useLocale();
  const container=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{
    if(container.current)container.current.scrollTop=0;
  },[results,filters]);
  const [menu,setMenu]=useState<{column:Column;anchor:HTMLElement}|null>(null);
  function update(key:string,value?:string[]){
    setMenu(null);
    const next={...filters};
    if(value)next[key]=value;else delete next[key];
    onChange(next);
  }
  function describe([op,...values]:string[]){
    if(op==='in')return values.map(v=>t(pretty(v))).join(', ');
    return [t(operators[op as keyof typeof operators]),values.join(' – ')].join(' ').trim();
  }
  return <>
    {Object.keys(filters).length>0&&<div className="filter-chips">
      {columns.filter(c=>filters[c.key]).map(c=><button key={c.key} type="button" disabled={disabled}
        onClick={()=>update(c.key)} aria-label={t('Clear')+' '+t(c.label)}>
        <strong>{t(c.label)}</strong> {describe(filters[c.key])}<X size={13}/>
      </button>)}
      <button type="button" className="filter-reset" disabled={disabled} onClick={()=>onChange({})}>{t('Clear column filters')}</button>
    </div>}
    <div className="table-wrap" ref={container}><table className="filter-table">
      <thead><tr>{columns.map(c=><th scope="col" key={c.key}>
        {c.kind==='action'?t(c.label):<button className="column-toggle" type="button" disabled={disabled}
          aria-label={t('Filter')+' '+t(c.label)} aria-haspopup="dialog" aria-expanded={menu?.column.key===c.key}
          data-filtered={!!filters[c.key]} onClick={e=>setMenu({column:c,anchor:e.currentTarget})}>
          {t(c.label)}<Filter size={14} fill={filters[c.key]?'currentColor':'none'} aria-hidden="true"/>
        </button>}
      </th>)}</tr></thead>
      <tbody>{children}
        {empty&&<tr><td className="filter-empty" colSpan={columns.length} role="status">{t('No matching rows')}</td></tr>}
      </tbody>
    </table></div>
    {menu&&<Menu column={menu.column} anchor={menu.anchor} filter={filters[menu.column.key]}
      close={()=>setMenu(null)} apply={value=>update(menu.column.key,value)}/>}
  </>;
}

// Check lists and two-year comparisons already contain the complete result.
type Cell=string|null;
function matches(cell:Cell,[op,a,b,...rest]:string[]){
  if(op==='blank')return cell===null;
  if(op==='filled')return cell!==null;
  if(cell===null)return false;
  const value=cell.toLowerCase(),term=a.toLowerCase();
  switch(op){
    case 'in':return [a,b,...rest].includes(cell);
    case 'contains':return value.includes(term);
    case 'excludes':return !value.includes(term);
    case 'starts':return value.startsWith(term);
    case 'ends':return value.endsWith(term);
    case 'eq':return value===term||Number(value)===Number(term);
    case 'ne':return Number(value)!==Number(term);
    case 'lt':return Number(value)<Number(term);
    case 'lte':return Number(value)<=Number(term);
    case 'gt':return Number(value)>Number(term);
    case 'gte':return Number(value)>=Number(term);
    case 'between':return Number(value)>=Number(a)&&Number(value)<=Number(b);
    default:return false;
  }
}

export function DetailTable<T>({columns,rows,rowKey}:{
  columns:(Column & {value:(row:T)=>Cell;display?:(row:T)=>ReactNode})[];rows:T[];rowKey:(row:T)=>string;
}){
  const [filters,setFilters]=useState<ColumnFilters>({});
  const visible=rows.filter(row=>columns.every(c=>!filters[c.key]||matches(c.value(row),filters[c.key])));
  return <FilterTable columns={columns} filters={filters} onChange={setFilters} empty={!visible.length}>
    {visible.map(row=><tr key={rowKey(row)}>{columns.map(c=><td key={c.key}>{c.display?c.display(row):c.value(row)}</td>)}</tr>)}
  </FilterTable>;
}
