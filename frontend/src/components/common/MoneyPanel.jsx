import { useId, useRef, useState } from 'react';
import { scaleLinear } from 'd3-scale';
import { Count } from './Count';
import { Panel } from './Panel';
import { Empty, ViewSwitch } from './ui';
import { useGlide } from '../../hooks/useGlide';
import { useSize } from '../../hooks/useSize';
import { useView } from '../../hooks/useView';
import { day, number, rupees } from '../../utils/format';
import { drawn, everyStep, outline, place } from './series';

const KINDS = [['premiums', 'Premiums', -1], ['payouts', 'Payouts', 1]]; const LEFT = 58; const TOP = 14; const BOTTOM = 28; const RIGHT = 14;
const clamp = (v, low, high) => Math.min(high, Math.max(low, v));
const UNITS = {
  week: { step: 7, one: 'week', many: 'weeks', name: (r) => `Week of ${day(r.at)}`, span: (a, b) => `Weeks of ${day(a.at)} to ${day(b.at)}` },
  day: { step: 1, one: 'day', many: 'days', name: (r) => day(r.at), span: (a, b) => `${day(a.at)} to ${day(b.at)}` },
};
const upper = (s) => s[0].toUpperCase() + s.slice(1);
const sum = (list, key) => list.reduce((n, w) => n + w[key], 0);

function Chart({ all, unit, from, to, setRange, bars, lit }) {
  const [box, width, height] = useSize(900, 330); const [at, setAt] = useState(null); const spot = (x) => place(x, unit.step); const [drag, setDrag] = useState(null); const plot = useRef(null); const id = useId();
  const w = Math.max(60, width - LEFT - RIGHT); const h = Math.max(60, height - TOP - BOTTOM); const shown = all.slice(from, to + 1); const edge = bars ? 0.55 : 0.06;
  const scale = scaleLinear([0, Math.max(1, ...shown.flatMap((x) => [x.premiums, x.payouts]))], [0, 1]).nice(4); const top = scale.domain()[1];
  const view = useGlide({ a: spot(all[from]) - edge, b: spot(all[to]) + edge, top, bars: bars ? 1 : 0, seen: 1 }, { seen: 0 });
  const px = (x) => ((x - view.a) / (view.b - view.a)) * w; const py = (v) => h - (v / view.top) * h; const active = at != null && at >= from && at <= to ? at : null; const pick = all[active];
  const near = (e) => { const r = plot.current.getBoundingClientRect(); const x = view.a + ((e.clientX - r.left) / r.width) * (view.b - view.a); return clamp(Math.round(x - spot(all[0])), from, to); };
  const every = Math.max(1, Math.ceil(shown.length / Math.max(1, Math.floor(w / 74))));
  const keys = (e) => {
    const go = { ArrowLeft: (active ?? to + 1) - 1, ArrowRight: (active ?? from - 1) + 1, Home: from, End: to }[e.key];
    if (go != null) { e.preventDefault(); setAt(clamp(go, from, to)); } else if (e.key === 'Escape' && active != null) { e.stopPropagation(); setAt(null); }
  };
  const drop = () => { if (drag && Math.abs(drag[1] - drag[0]) >= 1) setRange(Math.min(...drag), Math.max(...drag)); setDrag(null); };
  const said = pick && `${unit.name(pick)}: premiums ${rupees(pick.premiums)}, payouts ${rupees(pick.payouts)}${pick.count == null ? '' : ` in ${number(pick.count)} payouts`}`;
  return (
    <div ref={box} className="money-chart">
      <svg width={width} height={height} aria-hidden="true">
        <defs>{KINDS.map(([key]) => <linearGradient key={key} id={`${id}${key}`} x1="0" y1="0" x2="0" y2="1"><stop className={`ink-${key}`} offset="0" stopOpacity=".5" /><stop className={`ink-${key}`} offset="1" stopOpacity=".02" /></linearGradient>)}
          <clipPath id={`${id}c`}><rect x="-6" y={-TOP} width={(w + 12) * view.seen} height={h + TOP + 1} /></clipPath></defs>
        <g transform={`translate(${LEFT} ${TOP})`}>
          {scale.ticks(4).map((v) => <g key={v} className="money-grid" transform={`translate(0 ${py(v)})`}><path d={`M0 0H${w}`} /><text x="-10" dy=".32em" textAnchor="end">{rupees(v)}</text></g>)}
          {all.map((x, i) => i >= from && i <= to && (to - i) % every === 0 && <text key={x.at} className="money-day" x={px(spot(x))} y={h + 20} textAnchor={!bars && i === to && to > from ? 'end' : 'middle'} data-now={i === active || undefined}>{day(x.at)}</text>)}
          <g clipPath={`url(#${id}c)`}>
            {pick && <rect className="money-spot" x={px(spot(pick) - 0.5)} width={px(spot(pick) + 0.5) - px(spot(pick) - 0.5)} y={-TOP} height={h + TOP} />}
            {KINDS.map(([key, , side]) => { const line = outline(all.map((x) => [spot(x), x[key]]), view, w, h, side); const d = drawn(line); const area = `${d}L${line.at(-1)[0].toFixed(1)} ${h}L${line[0][0].toFixed(1)} ${h}Z`;
              return <g key={key} className="money-kind" data-dim={(lit && lit !== key) || undefined}><path d={area} fill={`url(#${id}${key})`} opacity={1 - view.bars} /><path className={`ink-${key}`} d={area} opacity={view.bars * 0.95} stroke="none" /><path className={`line-${key}`} data-line={key} d={d} opacity={1 - view.bars} /></g>; })}
          </g>
          {pick && <path className="money-cross" d={`M${px(spot(pick))} ${-TOP}V${h}`} opacity={1 - view.bars * 0.6} />}
          {KINDS.map(([key]) => all.map((x, i) => i >= from && i <= to && <circle key={key + x.at} className={`dot-${key}`} cx={px(spot(x))} cy={py(x[key])} r={i === active ? 6 : 3.5} opacity={(1 - view.bars) * (lit && lit !== key ? 0.2 : 1) * (view.seen === 1 ? 1 : 0)} />))}
          {drag && <rect className="money-pick" x={px(spot(all[Math.min(...drag)]))} width={px(spot(all[Math.max(...drag)])) - px(spot(all[Math.min(...drag)]))} y={-TOP} height={h + TOP} />}
        </g>
      </svg>
      <div ref={plot} className="money-plot" style={{ left: LEFT, right: RIGHT, bottom: BOTTOM }} role="slider" tabIndex={0} aria-label={upper(unit.one)} aria-valuemin={from + 1} aria-valuemax={to + 1} aria-valuenow={(active ?? to) + 1} aria-valuetext={said || `Use the arrow keys to read each ${unit.one}`}
        onKeyDown={keys} onBlur={() => setAt(null)} onPointerLeave={(e) => e.pointerType === 'mouse' && !drag && setAt(null)} onPointerMove={(e) => { const i = near(e); setAt(i); if (drag) setDrag([drag[0], i]); }}
        onPointerDown={(e) => { const i = near(e); setAt(i); if (e.pointerType === 'mouse' && e.button === 0 && to - from > 1) { e.currentTarget.setPointerCapture(e.pointerId); setDrag([i, i]); } }} onPointerUp={drop} onPointerCancel={() => setDrag(null)} />
      {pick && <div className="money-tip" aria-hidden="true" data-left={px(spot(pick)) > w / 2 || undefined} style={{ '--x': `${LEFT + px(spot(pick))}px` }}><b>{unit.name(pick)}</b>{KINDS.map(([key, label]) => <span key={key}><i className={`swatch-${key}`} />{label}<strong>{rupees(pick[key])}</strong></span>)}{pick.count != null && <small>{number(pick.count)} payouts</small>}</div>}
    </div>
  );
}

/** The whole period in small, with a window on the part shown above. */
function Range({ all, unit, from, to, setRange }) {
  const track = useRef(null); const grab = useRef(null); const last = all.length - 1; const top = Math.max(1, ...all.flatMap((x) => [x.premiums, x.payouts])); const small = { a: place(all[0], unit.step), b: place(all[last], unit.step), top, bars: 0 };
  const see = useGlide({ from, to });
  const move = (e) => { const g = grab.current; if (!g) return; const by = Math.round(((e.clientX - g.x) / track.current.offsetWidth) * last);
    if (g.what === 'from') setRange(clamp(g.from + by, 0, g.to - 1), g.to); else if (g.what === 'to') setRange(g.from, clamp(g.to + by, g.from + 1, last)); else { const d = clamp(by, -g.from, last - g.to); setRange(g.from + d, g.to + d); } };
  const take = (what) => ({ onPointerDown: (e) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); grab.current = { what, x: e.clientX, from, to }; }, onPointerMove: move, onPointerUp: () => { grab.current = null; }, onPointerCancel: () => { grab.current = null; } });
  const keys = (what) => (e) => { const by = { ArrowLeft: -1, ArrowRight: 1, Home: -last, End: last }[e.key]; if (by == null) return; e.preventDefault(); if (what === 'from') setRange(clamp(from + by, 0, to - 1), to); else setRange(from, clamp(to + by, from + 1, last)); };
  const handle = (what, i, low, high, label) => <button type="button" role="slider" className="range-end" aria-label={label} aria-valuemin={low + 1} aria-valuemax={high + 1} aria-valuenow={i + 1} aria-valuetext={unit.name(all[i])} style={{ left: `${(100 * see[what]) / last}%` }} onKeyDown={keys(what)} {...take(what)} />;
  return (
    <div className="range"><div ref={track} className="range-track">
      <svg viewBox="0 0 600 40" preserveAspectRatio="none" aria-hidden="true">{KINDS.map(([key]) => <path key={key} className={`line-${key}`} d={drawn(outline(all.map((x) => [place(x, unit.step), x[key]]), small, 600, 38, 0))} />)}</svg>
      <div className="range-window" style={{ left: `${(100 * see.from) / last}%`, right: `${100 - (100 * see.to) / last}%` }} {...take('both')} />
      {handle('from', from, 0, to - 1, `First ${unit.one} shown`)}{handle('to', to, from + 1, last, `Last ${unit.one} shown`)}
    </div></div>
  );
}

/** Money in and money out over time. rows: [{ at, premiums, payouts, count }], one for each day or week. count is left out where the API has none. */
export function MoneyPanel({ title, rows, by, period, name, extra, className, kpi }) {
  const unit = UNITS[by]; const all = everyStep(rows, unit.step); const last = all.length - 1; const counted = rows.some((r) => r.count != null); const [mode, setMode] = useView(name, 'area'); const [lit, setLit] = useState(null);
  const [range, keep] = useState({}); const find = (at) => all.findIndex((r) => r.at === at);
  // A zoom belongs to the period it was made in, and ends if its days are no longer there.
  const mine = range.period === period && find(range.from) >= 0 && find(range.to) > find(range.from); const from = mine ? find(range.from) : 0; const to = mine ? find(range.to) : last;
  const setRange = (a, b) => keep(a === 0 && b === last ? {} : { period, from: all[a].at, to: all[b].at }); const shown = all.slice(from, to + 1);
  return (
    <Panel title={title} className={className} kpi={kpi} extra={<>{extra}<ViewSwitch label="Chart" value={mode} onChange={setMode} options={[['area', 'Area'], ['bars', 'Bars']]} /></>}
      table={all.length > 0 && { head: [upper(unit.one), 'Premiums', 'Payouts', ...(counted ? ['Number of payouts'] : [])], rows: all.map((r) => [unit.name(r), rupees(r.premiums), rupees(r.payouts), ...(counted ? [number(r.count)] : [])]) }}>
      {all.length ? <>
        <div className="money-totals">
          {KINDS.map(([key, label]) => <div key={key} onPointerEnter={() => setLit(key)} onPointerLeave={() => setLit(null)}><span><i className={`swatch-${key}`} />{label}</span><Count value={Math.round(sum(shown, key))} format={rupees} className="money-total" /></div>)}
          {counted && <div><span>Payouts made</span><Count value={sum(shown, 'count')} format={(v) => number(Math.round(v))} className="money-total" /></div>}
          <p>{shown.length > 1 ? unit.span(shown[0], shown.at(-1)) : unit.name(shown[0])}{(from > 0 || to < last) && <button type="button" onClick={() => keep({})}>Show all {unit.many}</button>}</p>
        </div>
        <Chart all={all} unit={unit} from={from} to={to} setRange={setRange} bars={mode === 'bars'} lit={lit} />
        {all.length > 2 && <Range all={all} unit={unit} from={from} to={to} setRange={setRange} />}
      </> : <Empty>No premiums or payouts in this period</Empty>}
    </Panel>
  );
}
