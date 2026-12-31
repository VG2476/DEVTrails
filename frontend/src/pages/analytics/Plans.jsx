import { useState } from 'react';
import { hierarchy, treemap } from 'd3-hierarchy';
import { Count } from '../../components/common/Count';
import { Panel } from '../../components/common/Panel';
import { Empty } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { useSize } from '../../hooks/useSize';
import { number, rupees } from '../../utils/format';

/** Each plan takes as much of the field as it has workers. */
export function Plans({ plans }) {
  const [box, width, height] = useSize(1000, 210); const [chosen, setChosen] = useState(null); const settings = useData('/settings', { every: 1e8 });
  const total = plans.reduce((n, p) => n + p.workers, 0); const root = treemap().size([width, height])(hierarchy({ children: plans.filter((p) => p.workers > 0) }).sum((p) => p.workers || 0).sort((a, b) => b.value - a.value));
  return (
    <Panel title="Workers by plan" note="Each field is as big as its share of covered workers." className="span-all" table={{ head: ['Plan', 'Workers'], rows: plans.map((p) => [p.name, number(p.workers)]) }}>
      {total ? <div ref={box} className="plan-map" data-chosen={chosen || undefined} onPointerLeave={() => setChosen(null)}>{root.leaves().map(({ data: p, x0, x1, y0, y1 }) => { const terms = settings.data?.plans?.find((x) => x.name === p.name); const pc = (v, of) => `${(100 * v) / of}%`; return (
        <button key={p.name} type="button" className="plan-tile" data-plan={p.name.split(' ').at(-1).toLowerCase()} data-now={chosen === p.name || undefined} onPointerEnter={() => setChosen(p.name)} onFocus={() => setChosen(p.name)} onBlur={() => setChosen(null)} onClick={() => setChosen(p.name)} style={{ left: pc(x0, width), top: pc(y0, height), width: pc(x1 - x0, width), height: pc(y1 - y0, height) }}>
          <span><b>{p.name}</b><Count value={p.workers} format={(v) => number(Math.round(v))} /><small>{Math.round((100 * p.workers) / total)}% of workers</small>{terms && <small className="plan-terms">{rupees(terms.weekly_price)} a week, covers {terms.coverage_pct}%</small>}</span></button>); })}</div> : <Empty>Nobody is covered right now</Empty>}
    </Panel>
  );
}
