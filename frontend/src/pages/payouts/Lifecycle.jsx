import { useEffect, useRef, useState } from 'react';
import { useLive } from '../../context/live';
import { useSize } from '../../hooks/useSize';
import { number, PAYOUT } from '../../utils/format';
import { StatusMark } from './StatusMark';

// Where each status stands, as parts of the width and height: on a wide screen and on a phone.
const WIDE = { queued: [0.09, 0.27], sending: [0.4, 0.27], paid: [0.88, 0.27], retrying: [0.24, 0.76], on_hold: [0.56, 0.76], lapsed: [0.88, 0.76] };
const SLIM = { queued: [0.24, 0.13], sending: [0.24, 0.46], paid: [0.24, 0.8], retrying: [0.76, 0.13], on_hold: [0.76, 0.46], lapsed: [0.76, 0.8] };
// Every change the payout service makes by itself. A person sending a payout again puts it back at the start.
const WAYS = [['queued', 'sending'], ['sending', 'paid'], ['sending', 'retrying'], ['retrying', 'sending'], ['sending', 'on_hold'], ['on_hold', 'lapsed']];
const LAST = { paid: [['queued', 'sending'], ['sending', 'paid']], retrying: [['sending', 'retrying']], on_hold: [['sending', 'on_hold']] };

export function Lifecycle({ totals, status, onPick, near }) {
  const [box, width, height] = useSize(720, 300); const [lit, setLit] = useState(null); const beams = useRef(null); const { subscribe } = useLive(); const at = width < 480 ? SLIM : WIDE;
  useEffect(() => {
    let timer; const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    // A beam runs only when the server says that a payout has just moved.
    const stop = subscribe((e) => {
      if (e.type !== 'payouts' || !(e.status in WIDE)) return; setLit(e.status); clearTimeout(timer); timer = setTimeout(() => setLit(null), 1600); if (calm || document.hidden) return;
      (LAST[e.status] || []).forEach(([a, b], i) => { const path = beams.current?.querySelector(`[data-way="${a}-${b}"]`); if (path && !path.getAnimations().length) path.animate([{ strokeDashoffset: 0.2, opacity: 1 }, { strokeDashoffset: -1, opacity: 1 }], { duration: 700, delay: i * 420, easing: 'ease-in-out' }); });
    });
    return () => { stop(); clearTimeout(timer); };
  }, [subscribe]);
  const line = (a, b) => { const [x1, y1] = [at[a][0] * width, at[a][1] * height]; const [x2, y2] = [at[b][0] * width, at[b][1] * height]; const side = a === 'retrying' ? 16 : b === 'retrying' ? -16 : 0; // there and back run side by side
    const [mx, my] = [(x1 + x2) / 2 + (at === WIDE ? side : 0), (y1 + y2) / 2 + (at === SLIM ? side : 0)]; return y1 === y2 || x1 === x2 ? `M${x1} ${y1}L${x2} ${y2}` : `M${x1} ${y1}Q${at === WIDE ? `${mx} ${y1} ${mx} ${my}T${x2} ${y2}` : `${x1} ${my} ${mx} ${my}T${x2} ${y2}`}`; };
  return (
    <section className="tile" aria-labelledby="life"><h2 id="life">How a payout travels</h2><p>The numbers are payouts at each stop now. A beam runs when one moves.</p>
      <div ref={box} className="life" data-slim={at === SLIM || undefined}>
        <svg ref={beams} width={width} height={height} aria-hidden="true">{WAYS.map(([a, b]) => { const d = line(a, b); return <g key={a + b} data-status={b}><path className="life-way" d={d} /><path className="life-beam" data-way={`${a}-${b}`} d={d} pathLength="1" /></g>; })}</svg>
        {Object.entries(at).map(([key, [x, y]]) => { const n = totals(key).count; const inside = <><StatusMark status={key} /><strong>{number(n)}</strong><span>{PAYOUT[key][0]}</span></>;
          const same = { className: 'life-stop', 'data-status': key, 'data-lit': lit === key || undefined, 'data-near': near === key || undefined, style: { left: `${x * 100}%`, top: `${y * 100}%` } };
          return onPick[key] ? <button key={key} type="button" {...same} aria-pressed={status === key} onClick={onPick[key]}>{inside}</button> : <div key={key} {...same}>{inside}</div>; })}
      </div></section>
  );
}
