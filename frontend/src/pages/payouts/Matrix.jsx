import { useState } from 'react';
import { recording } from '../../api/recorded';
import { Loaded, Simulated } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { at, CAUSES, PAYOUT, rupeesExact } from '../../utils/format';
import { StatusMark } from './StatusMark';

/** One square for each payout, up to the latest hundred that match the filter. */
export function Matrix({ query, onOpen, near, onNear }) {
  const list = useData(`/payouts?page=1&size=${recording.isOn() ? 20 : 100}${query}`, { on: ['payouts'] }); const [now, setNow] = useState(0);
  const keys = (e) => { const all = [...e.currentTarget.querySelectorAll('button')]; const i = all.indexOf(document.activeElement); const wide = all.filter((b) => b.offsetTop === all[0].offsetTop).length;
    const to = { ArrowLeft: i - 1, ArrowRight: i + 1, ArrowUp: i - wide, ArrowDown: i + wide, Home: 0, End: all.length - 1 }[e.key]; if (to == null) return; e.preventDefault(); all[Math.min(all.length - 1, Math.max(0, to))].focus(); };
  return (
    <section className="tile matrix-tile"><h2>Latest payouts</h2><p>Each square is one payout, newest first.</p>
      <Loaded from={list} empty="Nothing to show" isEmpty={(d) => !d.items.length}>{({ items }) => { const i = Math.max(0, items.findIndex((p) => p.id === near)); const p = items[near ? i : Math.min(now, items.length - 1)]; return (
        <>
          <div className="matrix" role="group" aria-label="Latest payouts, newest first" onKeyDown={keys} onPointerLeave={() => onNear(null)}>{items.map((x, n) => (
            <button key={x.id} type="button" data-status={x.status} data-near={x.id === near || undefined} style={{ '--i': n }} tabIndex={n === Math.min(now, items.length - 1) ? 0 : -1} aria-label={`${rupeesExact(x.amount)} to ${x.worker}, ${PAYOUT[x.status][0]}`}
              onPointerEnter={() => { setNow(n); onNear(x); }} onFocus={() => { setNow(n); onNear(x); }} onBlur={() => onNear(null)} onClick={(e) => onOpen(x, e.currentTarget.getBoundingClientRect())}>{x.status !== 'paid' && <StatusMark status={x.status} />}</button>))}</div>
          <div className="matrix-now"><StatusMark key={p.status} status={p.status} /><div><b>{p.worker}</b><small>{CAUSES[p.cause]}, {p.area}. {at(p.paid_at || p.created_at)}</small></div><div><strong>{rupeesExact(p.amount)}</strong><small>{PAYOUT[p.status][0]}</small></div><Simulated when={p.is_simulated} /></div>
          <ul className="matrix-key">{Object.keys(PAYOUT).filter((k) => items.some((x) => x.status === k)).map((k) => <li key={k} data-status={k}><i />{PAYOUT[k][0]}</li>)}</ul>
        </>); }}</Loaded>
    </section>
  );
}
