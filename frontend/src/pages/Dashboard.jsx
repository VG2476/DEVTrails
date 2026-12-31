import { useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { BoardList } from '../components/common/BoardList';
import { Badge, Card, Cell, Facts, Loaded, PageTitle, Simulated } from '../components/common/ui';
import { useOverview } from '../context/overview';
import { useData } from '../hooks/useData';
import { at, number, PAYOUT, rupeesExact, severity } from '../utils/format';
import { CityNow } from './dashboard/CityNow';
import { Flow } from './dashboard/Flow';
import { Covered, Money, Paid, Ratio, Speed } from './dashboard/tiles';

const Ok = ({ ok, children }) => <Badge kind={ok ? 'success' : 'danger'}>{children || (ok ? 'Working' : 'Down')}</Badge>;

function Health() {
  const health = useData('/health/detail', { every: 15000 });
  return (
    <Card title="System health" extra={<Link className="text-sm underline" to="/system">See more</Link>}><Loaded from={health}>{(h) => {
      const count = (kind) => h.processes.filter((p) => p.kind === kind).length;
      return <Facts rows={[
        ['Main database', <Ok key="m" ok={h.mysql} />], ['Standby database', h.standby ? <Ok key="s" ok={h.standby.up}>{h.standby.up ? `${h.standby.seconds_behind} s behind` : 'Down'}</Ok> : 'Not set up'],
        ['Redis', <Ok key="r" ok={h.redis}>{h.redis ? 'Working' : 'Down, using MySQL'}</Ok>], ['Models', <Ok key="mo" ok={Object.values(h.models).every(Boolean)}>{Object.values(h.models).every(Boolean) ? 'Loaded' : 'Using fixed rules'}</Ok>],
        ['API, workers, schedulers', `${count('api')}, ${count('worker')}, ${count('scheduler')}`], ['Jobs waiting', number(h.queue.waiting)], ['Failed jobs', h.queue.failed ? <Link key="f" className="text-gigkavach-red underline" to="/settings">{h.queue.failed}</Link> : 0],
        ['Areas last checked', at(h.last_check)], h.weather_down ? ['Areas with no weather data', h.weather_down] : null]} />;
    }}</Loaded></Card>
  );
}

export default function Dashboard() {
  const main = useOverview(); const { reload } = main; const [again] = useState(Boolean(main.data));
  useEffect(() => { if (again) reload(); }, [again, reload]); // the menu may have loaded these a while ago
  const zones = useData('/zones', { on: ['dci'] });
  const payouts = useData('/payouts?page=1&size=20', { on: ['payouts'] });
  return (
    <>
      <PageTitle title="Dashboard" text="Rain, claims and payouts as they happen. Every number is read from the database." figure={main.data && { shape: 'text', value: number(main.data.active_workers), label: 'Workers covered now' }} />
      <Loaded from={main}>{(d) => {
        const month = d.last_28_days;
        const todo = [[d.in_review, 'claims to review', '/fraud'], [d.open_appeals, 'open appeals', '/fraud?tab=appeals'], [d.on_hold, 'payouts on hold', '/payouts?status=on_hold']].filter(([n]) => n);
        return (
          <>
            {(month.loss_ratio_high || todo.length > 0) && <section className="attention" aria-label="Needs attention">
              {month.loss_ratio_high && <p role="alert" className="notice"><AlertTriangle className="w-5 h-5 shrink-0" aria-hidden />Payouts were {month.loss_ratio}% of premiums over 28 days, above the {month.loss_ratio_alert}% limit.</p>}
              {todo.map(([n, text, to]) => <Link key={to} to={to} className="notice hover:underline"><b>{number(n)}</b> {text}</Link>)}
            </section>}
            <div className="bento">
              <CityNow zones={zones} open={d.open_events} /><Paid d={d} /><Ratio month={month} />
              <Flow d={d} zones={zones.data} />
              <Covered /><Speed seconds={month.average_seconds} /><Money trend={d.trend} />
            </div>
          </>);
      }}</Loaded>
      <div className="grid lg:grid-cols-3 gap-6">
        <Card title="Latest payouts" className="lg:col-span-2">
          <Loaded from={payouts} empty="No payouts yet" isEmpty={(d) => !d.items.length}>{(d) => <BoardList up extra={<Link to="/payouts" className="text-sm text-emerald-700 dark:text-emerald-400 hover:underline">See all</Link>} name="latest" label="Latest payouts" items={d.items.slice(0, 8)} head={['Worker', 'Area', 'Amount', 'Status', 'Time']}
            card={(p) => ({ title: p.worker, sub: p.area, tags: <><Badge kind={PAYOUT[p.status][1]}>{PAYOUT[p.status][0]}</Badge><Simulated when={p.is_simulated} /></>, foot: at(p.paid_at || p.created_at), value: rupeesExact(p.amount), tone: p.status === 'paid' ? 'good' : 'warn', to: `/payouts?open=${p.id}` })} row={(p) => (
            <tr key={p.id}><Cell>{p.worker}</Cell><Cell>{p.area}</Cell><Cell>{rupeesExact(p.amount)}</Cell><Cell><div className="flex gap-1"><Badge kind={PAYOUT[p.status][1]}>{PAYOUT[p.status][0]}</Badge><Simulated when={p.is_simulated} /></div></Cell><Cell className="whitespace-nowrap">{at(p.paid_at || p.created_at)}</Cell></tr>)} />}</Loaded>
        </Card>
        <div className="space-y-6">
          <Card title="Highest scores now"><Loaded from={zones} empty="No areas set up">{(list) => <ul className="space-y-2 text-sm">{list.slice(0, 5).map((z) => <li key={z.pincode}><Link to={`/heatmap?area=${z.pincode}`} className="flex justify-between gap-2 hover:underline"><span>{z.area}, {z.city}</span><Badge kind={severity(z.score)[2]}>{z.score ?? '–'} {severity(z.score)[0]}</Badge></Link></li>)}</ul>}</Loaded></Card>
          <Health />
        </div>
      </div>
    </>
  );
}
