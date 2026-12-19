import {useEffect, useState} from 'react';
import {ArrowUpRight, FlaskConical, X} from 'lucide-react';
import {useLocale} from './i18n';
import './demo-toast.css';

const messages: Record<string, string> = {
  Overview: 'All displayed preview values are invented. Not saved or exported.',
  PharmaGuard: 'Prices are simulated. No real pharmacy or price violation is identified.',
  PharmaWatch: 'Stock scenarios are simulated. National trade totals cannot confirm local shortages.'
};

export default function DemoToast({page, onSources}: {page:string; onSources:()=>void}) {
  const {t}=useLocale();
  const [visible,setVisible]=useState(true);
  useEffect(()=>{
    if (!visible) return;
    const timer=window.setTimeout(()=>setVisible(false),15000);
    return ()=>window.clearTimeout(timer);
  },[visible]);

  if (!visible) return null;
  return <aside className="demo-toast" aria-label={t('DEMONSTRATION ENVIRONMENT')}>
    <div className="toast-header">
      <FlaskConical size={18} aria-hidden="true"/>
      <strong>{t('DEMONSTRATION ENVIRONMENT')}</strong>
      {page!=='Data & Sources' && window.location.protocol!=='file:' &&
        <button type="button" className="toast-sources" onClick={onSources} aria-label={t('Source status')} title={t('Source status')}>
          <span>{t('Source status')}</span><ArrowUpRight size={14} aria-hidden="true"/>
        </button>}
      <button type="button" className="toast-close" aria-label={t('Close')} onClick={()=>setVisible(false)}>
        <X size={16} aria-hidden="true"/>
      </button>
    </div>
    <p aria-live="polite">{t(messages[page] ?? 'All price observations and inventory scenarios are synthetic. Public source connectors are not yet verified.')}</p>
  </aside>;
}
