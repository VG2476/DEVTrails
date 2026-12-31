import { useState } from 'react';
import { CauseIcon } from '../../components/common/CauseIcon';
import { Count } from '../../components/common/Count';
import { Panel } from '../../components/common/Panel';
import { Empty } from '../../components/common/ui';
import { CAUSES, number, rupees } from '../../utils/format';

const many = (n, one, more = `${one}s`) => `${number(n)} ${n === 1 ? one : more}`;
/** One ring for each cause. A full circle would be all the money paid out in the period. */
export function Causes({ causes }) {
  const [chosen, setChosen] = useState(null); const all = causes.reduce((n, c) => n + c.paid, 0); const step = Math.min(17, 66 / causes.length);
  const now = causes.find((c) => c.cause === chosen) || causes[0]; const share = (c) => (all ? c.paid / all : 0);
  return (
    <Panel title="Paid by cause" note="A full ring is everything paid out." className="span-5" table={causes.length > 0 && { head: ['Cause', 'Paid', 'Claims', 'Disruptions'], rows: causes.map((c) => [CAUSES[c.cause], rupees(c.paid), number(c.claims), number(c.events)]) }}>
      {causes.length ? <div className="rings">
        <div className="rings-dial"><svg viewBox="0 0 240 240" aria-hidden="true">{causes.map((c, i) => { const r = 112 - i * step - step / 2; return (
          <g key={c.cause} data-now={c === now || undefined} onPointerEnter={() => setChosen(c.cause)}><circle className="ring-back" cx="120" cy="120" r={r} strokeWidth={step - 5} /><circle className="ring-now" cx="120" cy="120" r={r} strokeWidth={step - 5} pathLength="1" style={{ strokeDasharray: `${share(c)} 2`, animationDelay: `${i * 90}ms` }} opacity={c.paid ? undefined : 0} transform="rotate(-90 120 120)" /></g>); })}</svg>
          <div className="rings-middle"><CauseIcon key={now.cause} cause={now.cause} moving /><Count value={share(now) * 100} format={(v) => `${Math.round(v)}%`} /></div></div>
        <ul className="rows">{causes.map((c) => <li key={c.cause}><button type="button" aria-pressed={c === now} onClick={() => setChosen(c.cause)} onFocus={() => setChosen(c.cause)} onPointerEnter={() => setChosen(c.cause)}><CauseIcon cause={c.cause} moving={c === now} /><span><b>{CAUSES[c.cause]}</b><small>{many(c.claims, 'claim')} from {many(c.events, 'disruption')}</small></span><strong>{rupees(c.paid)}</strong></button></li>)}</ul>
      </div> : <Empty>No disruptions in this period</Empty>}
    </Panel>
  );
}
