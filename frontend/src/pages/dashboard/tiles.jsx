import { useMemo, useState } from 'react';
import { Count } from '../../components/common/Count';
import { MoneyPanel } from '../../components/common/MoneyPanel';
import { everyStep } from '../../components/common/series';
import { Loaded, ViewSwitch } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { date, number, rupees } from '../../utils/format';

const daily = (trend) => everyStep(trend.map((t) => ({ at: t.day, premiums: t.premiums, payouts: t.payouts })), 1);

export function Paid({ d }) {
  const days = useMemo(() => daily(d.trend), [d.trend]); const [at, setAt] = useState(null);
  const top = Math.max(1, ...days.map((t) => t.payouts)); const x = (i) => (days.length > 1 ? (i / (days.length - 1)) * 100 : 50); const y = (v) => 38 - (v / top) * 34;
  const line = days.map((t, i) => `${i ? 'L' : 'M'}${x(i).toFixed(2)} ${y(t.payouts).toFixed(2)}`).join(''); const pick = days[at];
  return (
    <section className="tile" data-kpi="paid"><h2>Paid out today</h2><Count className="kpi-value" value={d.today.payouts} format={rupees} /><p>{pick ? `${date(pick.at)}: ${rupees(pick.payouts)} paid` : `${number(d.today.count)} payouts today. Below, the last 28 days.`}</p>
      {days.length > 1 && <svg className="spark" viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true" onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setAt(Math.min(days.length - 1, Math.max(0, Math.round(((e.clientX - r.left) / r.width) * (days.length - 1))))); }} onPointerLeave={() => setAt(null)}>
        <path className="spark-area" d={`${line}L100 40L0 40Z`} /><path className="spark-line" d={line} />{pick && <path className="spark-at" d={`M${x(at)} 0V40`} />}</svg>}
    </section>
  );
}

const arc = (from, to, r) => { const p = (v) => { const a = Math.PI * (0.75 + 1.5 * v); return `${60 + Math.cos(a) * r} ${60 + Math.sin(a) * r}`; }; return `M${p(from)}A${r} ${r} 0 ${to - from > 2 / 3 ? 1 : 0} 1 ${p(to)}`; };
export function Ratio({ month }) {
  const full = Math.max(100, month.loss_ratio_alert * 1.5, Math.ceil(month.loss_ratio / 50) * 50); const limit = month.loss_ratio_alert / full;
  return (
    <section className="tile kpi-side" data-kpi="ratio" data-high={month.loss_ratio_high || undefined}>
      <div><h2>Payouts ÷ premiums</h2><Count className="kpi-value" value={month.loss_ratio} format={(v) => `${+v.toFixed(1)}%`} /><p>{rupees(month.payouts)} of {rupees(month.premiums)} in 28 days. The limit is {month.loss_ratio_alert}%.</p></div>
      <svg className="gauge" viewBox="0 0 120 108" aria-hidden="true"><path className="gauge-back" d={arc(0, 1, 46)} /><path className="gauge-now" pathLength="1" style={{ strokeDasharray: `${Math.min(1, month.loss_ratio / full)} 2` }} d={arc(0, 1, 46)} /><path className="gauge-limit" d={(() => { const a = Math.PI * (0.75 + 1.5 * limit); return `M${60 + Math.cos(a) * 36} ${60 + Math.sin(a) * 36}L${60 + Math.cos(a) * 57} ${60 + Math.sin(a) * 57}`; })()} /></svg>
    </section>
  );
}

export function Speed({ seconds: s }) {
  const minutes = s != null && s >= 90; const lit = s == null ? 0 : minutes ? 60 : Math.min(60, Math.round(s));
  return (
    <section className="tile kpi-side" data-kpi="speed">
      <div><h2>Average time to pay</h2><Count className="kpi-value" value={s} format={(v) => (v == null ? '–' : minutes ? `${Math.round(v / 60)} min` : `${Math.round(v)} s`)} /><p>From approval, over 28 days.{!minutes && s != null && ' The dial is one minute.'}</p></div>
      <svg className="gauge" viewBox="0 0 120 120" aria-hidden="true">{Array.from({ length: 60 }, (_, i) => { const a = (i / 60) * Math.PI * 2 - Math.PI / 2; const r = i % 5 ? 45 : 41; return <path key={i} className={i < lit ? 'tick lit' : 'tick'} d={`M${60 + Math.cos(a) * r} ${60 + Math.sin(a) * r}L${60 + Math.cos(a) * 53} ${60 + Math.sin(a) * 53}`} />; })}</svg>
    </section>
  );
}

const PLAN = (name) => name.split(' ').at(-1).toLowerCase();
export function Covered() {
  const month = useData('/analytics?weeks=4', { on: ['policies'] }); const everyone = useData('/workers?page=1&size=20', { every: 1e8 });
  return (
    <section className="tile" data-kpi="covered"><h2>Who is covered</h2><Loaded from={month}>{({ plans }) => {
      const covered = plans.reduce((n, p) => n + p.workers, 0); const none = Math.max(0, (everyone.data?.total ?? covered) - covered); const groups = [...plans.filter((p) => p.workers).map((p) => [p.name, p.workers, PLAN(p.name)]), ...(none ? [['without cover', none, null]] : [])];
      return <><p>One dot is one worker.</p>
        <div className="dots" role="img" aria-label={groups.map(([name, n, plan]) => `${n} ${plan ? 'on ' : ''}${name}`).join(', ')}>{groups.flatMap(([name, n, plan]) => Array.from({ length: n }, (_, i) => <i key={`${name}${i}`} data-plan={plan || undefined} />))}</div>
        <ul className="dots-key" aria-hidden="true">{groups.map(([name, n, plan]) => <li key={name}><i data-plan={plan || undefined} /><b>{n}</b> {plan ? name.replace('Shield ', '') : 'No cover'}</li>)}</ul></>;
    }}</Loaded></section>
  );
}

const PERIODS = [['28', '28 days'], ['14', '14 days'], ['7', '7 days']];
export function Money({ trend }) {
  const [days, setDays] = useState('28'); const rows = useMemo(() => daily(trend).slice(-Number(days)), [trend, days]);
  return <MoneyPanel title="Premiums and payouts" name="dashboard-money" by="day" kpi="money" period={days} rows={rows} extra={<ViewSwitch label="Period" value={days} onChange={setDays} options={PERIODS} />} />;
}
