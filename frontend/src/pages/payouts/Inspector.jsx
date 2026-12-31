import { useCallback, useEffect, useRef } from 'react';
import { Mark } from '../../components/common/Mark';
import { Drawer, Loaded, Simulated } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { at, CAUSES, PAYOUT, rupeesExact, titled } from '../../utils/format';
import { StatusMark } from './StatusMark';

const SAYS = { queued: 'Saved in the database, waiting for a worker process', sending: 'Handed to the payment gateway', retrying: 'The gateway said no, so it will be tried again', paid: 'The money reached the UPI ID', on_hold: 'Waiting for a correct UPI ID or a person', lapsed: 'Nobody could be paid in time', cancelled: 'Stopped before any money moved' };
const SIMULATED = 'The mock payment gateway confirmed it. No real money moved';
const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const later = (a, b) => { const s = (new Date(b) - new Date(a)) / 1000; if (!(s >= 0)) return null; return s < 1 ? 'less than a second later' : s < 90 ? `${Math.round(s)} s later` : s < 5400 ? `${Math.round(s / 60)} min later` : s < 172800 ? `${Math.round(s / 3600)} h later` : `${Math.round(s / 86400)} days later`; };

/** The payout as a slip of holographic paper. Only money that has arrived is called a receipt. */
function Receipt({ p, slip }) {
  const move = (e) => { const r = e.currentTarget.getBoundingClientRect(); e.currentTarget.style.setProperty('--mx', (e.clientX - r.left) / r.width); e.currentTarget.style.setProperty('--my', (e.clientY - r.top) / r.height); };
  const rows = [['To', p.worker], ['UPI ID', p.upi_id], p.cause && ['For', `${CAUSES[p.cause]}, ${p.area}`], p.part === 'balance' && ['Part', 'Second half'], p.gateway && ['Gateway', p.gateway === 'mock' ? 'Mock, no real money' : titled(p.gateway)], ['Reference', p.gateway_ref], p.created_at && ['Saved', at(p.created_at)], p.paid_at && ['Paid', at(p.paid_at)], p.status === 'on_hold' && p.hold_until && ['Held until', at(p.hold_until)], p.status !== 'paid' && ['Last problem', p.last_error]];
  return (
    <div ref={slip} className="receipt" data-status={p.status} onPointerMove={move}><div className="receipt-sheen" aria-hidden="true" />
      <div className="receipt-top"><span><Mark />GigKavach</span><span>{p.status === 'paid' ? 'Receipt' : 'Payout'}</span></div>
      <div className="receipt-sum"><strong>{rupeesExact(p.amount)}</strong><span><StatusMark key={p.status} status={p.status} />{PAYOUT[p.status][0]}<Simulated when={p.is_simulated} /></span></div>
      <dl>{rows.filter((r) => r && r[1]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></div>
  );
}

/** from is where the payout was on the page when it was opened: its slip grows out of that place. */
export function Inspector({ id, item, from, onClose, action }) {
  const payout = useData(`/payouts/${id}`, { on: ['payouts'] }); const slip = useRef(null); const start = useRef(from); const p = payout.data ? { ...item, ...payout.data, attempts: undefined } : item;
  useEffect(() => {
    const a = start.current; const el = slip.current; if (!a || !el?.animate || calm()) return undefined;
    const panel = el.closest('.drawer'); const own = el.getBoundingClientRect(); const b = { left: own.left - panel.getBoundingClientRect().left + window.innerWidth - panel.offsetWidth, top: own.top };
    const ghost = document.createElement('div'); ghost.className = 'receipt-ghost'; Object.assign(ghost.style, { left: `${b.left}px`, top: `${b.top}px`, width: `${own.width}px`, height: `${own.height}px` }); document.body.append(ghost);
    el.animate([{ opacity: 0 }, { opacity: 0, offset: 0.7 }, { opacity: 1 }], 460);
    const run = ghost.animate([{ transform: `translate(${a.left - b.left}px, ${a.top - b.top}px) scale(${a.width / own.width}, ${a.height / own.height})`, opacity: 0.9 }, { transform: 'none', opacity: 1, offset: 0.8 }, { transform: 'none', opacity: 0 }], { duration: 460, easing: 'cubic-bezier(.3,.7,.2,1)' });
    run.onfinish = () => ghost.remove(); return () => { run.cancel(); ghost.remove(); };
  }, []);
  const leave = useCallback(() => { const panel = document.querySelector('.inspector'); if (calm() || !panel?.animate) onClose(); else panel.animate([{ transform: 'none' }, { transform: 'translateX(100%)' }], { duration: 190, easing: 'ease-in', fill: 'forwards' }).onfinish = onClose; }, [onClose]);
  return (
    <Drawer title="Payout" className="inspector" onClose={leave}>
      {p && <Receipt p={p} slip={slip} />}{p && action?.(p)}
      <Loaded from={payout}>{(d) => (
        <div className="history"><h3>Payment history</h3>
          <ol aria-label="Status changes">{d.audit.map((a, i) => <li key={i} data-status={a.new_status} style={{ '--i': i }}><StatusMark status={a.new_status} /><div><b>{PAYOUT[a.new_status]?.[0] || titled(a.new_status)}</b><p>{a.new_status === 'paid' && p.gateway === 'mock' ? SIMULATED : SAYS[a.new_status]}</p><small>{at(a.created_at)}{i > 0 && later(d.audit[i - 1].created_at, a.created_at) && `, ${later(d.audit[i - 1].created_at, a.created_at)}`}</small></div></li>)}</ol>
          <p className="history-note">The database writes these changes itself.</p>
          {d.attempts.length > 0 && <><h3>Tries at the gateway</h3><ul className="tries">{d.attempts.map((t, i) => <li key={i}><b>Try {t.attempt_no}: {titled(t.outcome).toLowerCase()}</b><span>{at(t.created_at)}</span>{t.detail && <p>{t.detail}</p>}</li>)}</ul></>}
        </div>)}</Loaded>
    </Drawer>
  );
}
