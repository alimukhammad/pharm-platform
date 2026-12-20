import {createContext, useContext, useEffect, useId, useRef} from 'react';
import {createPortal} from 'react-dom';
import {Activity, CircleHelp, ShieldCheck, X} from 'lucide-react';
import {useLocale} from './i18n';

const guides = {
  PharmaGuard: {
    icon: ShieldCheck,
    title: 'Which pharmacies may be selling medicines above permitted prices, and which cases deserve investigation first?',
    problem: 'Comparing different pack sizes can make a price look too high.',
    solution: 'PharmaGuard flags simulated prices above the reference for matching packs. Start with the largest percentage differences and choose “Inspect evidence” to check the calculation.',
    example: 'In this demo, a pack priced at 14,500 UZS exceeds its 12,000 UZS reference by 2,500 UZS (20.8%).'
  },
  PharmaWatch: {
    icon: Activity,
    title: 'Which medicines are at risk of becoming unavailable, where, and why?',
    problem: 'A medicine can run out in one region even when national import volumes are high.',
    solution: 'Compare simulated stock, daily demand and delivery times by medicine and region. Choose “Inspect scenario” to see why supplies might run out before the next delivery.',
    example: 'In this simulation, Region A has 6 days of medicine left. Delivery takes 10 days, leaving a 4-day gap.'
  }
};

export const GuideTarget = createContext<HTMLDivElement|null>(null);

export default function WorkspaceGuide({name,ready}: {name: keyof typeof guides;ready:boolean}) {
  const target = useContext(GuideTarget);
  const {t} = useLocale();
  const guide = guides[name];
  const Icon = guide.icon;
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  // Help is available immediately. Open it automatically after a successful load.
  useEffect(() => {
    if (!ready) return;
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, [ready]);

  return <>
    {target && createPortal(
    <button ref={trigger} type="button" className="guide-trigger" aria-haspopup="dialog"
      title={t('How it works')} aria-label={t('How it works')}
      onClick={() => dialog.current?.showModal()}>
      <CircleHelp size={22} aria-hidden="true"/>
    </button>,target)}
    {createPortal(
      <dialog className="workspace-guide" ref={dialog} aria-labelledby={titleId}
        onClose={event => {
          // Native close fires asynchronously. Don't steal focus from the next field.
          if (!event.currentTarget.open && document.activeElement === document.body) {
            trigger.current?.focus({preventScroll:true});
          }
        }}>
        <div className="guide-header">
          <span><Icon size={19} aria-hidden="true"/>{name}</span>
          <button type="button" className="guide-close" aria-label={t('Close')}
            onClick={() => dialog.current?.close()}><X size={18}/></button>
        </div>
        <h2 id={titleId}>{t(guide.title)}</h2>
        <h3>{t('Problem')}</h3>
        <p>{t(guide.problem)}</p>
        <h3>{t('Solution')}</h3>
        <p>{t(guide.solution)}</p>
        <p className="guide-example">{t(guide.example)}</p>
        <button type="button" className="btn btn-primary" onClick={() => dialog.current?.close()}>
          {t('Got it')}
        </button>
      </dialog>, document.body
    )}
  </>;
}
