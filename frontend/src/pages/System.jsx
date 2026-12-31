import { AlertTriangle, CheckCircle2, OctagonAlert, RefreshCw } from 'lucide-react';
import { BoardList } from '../components/common/BoardList';
import { HourBars } from '../components/common/charts';
import { Badge, Button, Card, Cell, Empty, Facts, Loaded, PageTitle, Stat, Stats } from '../components/common/ui';
import { useData } from '../hooks/useData';
import { at, number, time } from '../utils/format';

const QUEUES = { zones: 'Area checks', claims: 'Claims', payouts: 'Payouts', messages: 'Messages' };
const SOURCES = { api: 'Web request', job: 'Background job', schedule: 'Scheduler', worker: 'Worker' };
const some = (n, word) => `${number(n)} ${word}${n === 1 ? '' : 's'}`;
const lasting = (s) => (s == null ? '–' : s < 60 ? `${s} s` : `${Math.round(s / 60)} min`);

function Verdict({ d }) {
  if (!d.problems.length) return <Card><p className="flex items-center gap-3 font-semibold"><CheckCircle2 className="w-6 h-6 text-green-600 dark:text-green-400" aria-hidden />Everything is working</p></Card>;
  return (
    <Card title="Needs attention"><ul className="space-y-3 text-sm">{d.problems.map((p) => { const bad = p.level === 'bad'; const Icon = bad ? OctagonAlert : AlertTriangle; return (
      <li key={p.text} className="flex items-start gap-3"><Icon className={`w-5 h-5 shrink-0 ${bad ? 'text-red-600 dark:text-red-400' : 'text-amber-600 dark:text-amber-400'}`} aria-hidden /><Badge kind={bad ? 'danger' : 'warning'}>{bad ? 'Urgent' : 'Warning'}</Badge><span>{p.text}</span></li>); })}</ul></Card>
  );
}

function Queues({ items }) {
  const state = (q) => (q.failed ? <Badge kind="danger">{q.failed} failed</Badge> : q.oldest > 60 ? <Badge kind="warning">Slow</Badge> : <Badge kind="success">Keeping up</Badge>);
  return <Card title="Queues"><BoardList up name="queues" label="Queues" items={items} id={(q) => q.topic} head={['Queue', 'Waiting', 'Oldest wait', 'Planned for later', 'Done in the last hour', '']}
    card={(q) => ({ title: QUEUES[q.topic], sub: `${number(q.done)} done in the last hour`, tags: state(q), foot: q.waiting ? `Oldest has waited ${lasting(q.oldest)}` : q.later ? `${number(q.later)} planned for later` : 'Nothing waiting', value: number(q.waiting), tone: q.failed ? 'bad' : q.oldest > 60 ? 'warn' : 'good' })}
    row={(q) => <tr key={q.topic}><Cell>{QUEUES[q.topic]}</Cell><Cell>{number(q.waiting)}</Cell><Cell>{q.waiting ? lasting(q.oldest) : '–'}</Cell><Cell>{number(q.later)}</Cell><Cell>{number(q.done)}</Cell><Cell>{state(q)}</Cell></tr>} /></Card>;
}

function Errors({ items }) {
  const where = (e) => `${SOURCES[e.source]}: ${e.place}`;
  return <Card title="Errors in the last 7 days"><Loaded from={{ data: items }} empty="None. Only unexpected errors are listed here.">{(rows) => <BoardList up name="errors" label="Errors" items={rows} id={(e) => e.source + e.place + e.error} head={['Error', 'Where', 'Times', 'Last seen']}
    card={(e) => ({ title: e.error, sub: where(e), foot: `Last seen ${at(e.last_at)}`, value: some(e.times, 'time'), tone: 'warn' })} row={(e) => <tr key={e.source + e.place + e.error}><Cell>{e.error}</Cell><Cell className="break-all">{where(e)}</Cell><Cell>{number(e.times)}</Cell><Cell>{at(e.last_at)}</Cell></tr>} />}</Loaded></Card>;
}

function Running({ h }) {
  const kinds = [['api', 'API servers'], ['worker', 'Workers'], ['scheduler', 'Schedulers']].map(([kind, name]) => [name, `${h.processes.filter((p) => p.kind === kind).length} running`]);
  return <Card title="What is running"><Facts rows={[['Main database', h.mysql ? 'Working' : 'Down'], h.standby && ['Standby database', h.standby.up ? `${h.standby.seconds_behind} s behind` : 'Down'], ['Redis', h.redis ? 'Working' : 'Down, using MySQL'], ...kinds, ['Areas last checked', at(h.last_check)]]} /></Card>;
}

export default function System() {
  const main = useData('/monitoring', { every: 15000 }); const d = main.data;
  return (
    <>
      <PageTitle title="System" text="Is GigKavach itself all right? Checked every 15 seconds." figure={d && { shape: 'text', value: number(d.payouts.count), label: 'Payouts sent, last 24 hours' }} />
      <Loaded from={main}>{() => (
        <>
          {main.error ? <Card title="Needs attention"><p role="alert" className="text-sm">The system can&apos;t be reached right now. The numbers below are from {at(d.checked_at)}.</p></Card> : <Verdict d={d} />}
          <div className="flex flex-wrap items-center gap-3 text-sm"><Button variant="outline" small onClick={main.reload}><RefreshCw className="w-4 h-4" aria-hidden />Check now</Button><span className="text-gray-500 dark:text-gray-400">Checked {at(d.checked_at)}</span></div>
          <Stats><Stat label="Typical payout" value={lasting(d.payouts.typical)} note="From decision to money sent" /><Stat label="Slowest 5%" value={d.payouts.slow == null ? '–' : `${lasting(d.payouts.slow)} or more`} /><Stat label="Jobs waiting" value={number(d.queues.reduce((n, q) => n + q.waiting, 0))} /><Stat label="Oldest waiting job" value={lasting(Math.max(...d.queues.map((q) => q.oldest)))} /></Stats>
          <Queues items={d.queues} />
          <div className="grid lg:grid-cols-2 gap-6">
            <Card title="Payouts sent by hour">{d.payouts.count ? <HourBars data={d.payouts.hours} label={time} name="Payouts" /> : <Empty>No payouts in the last 24 hours</Empty>}</Card>
            <Running h={d.health} />
          </div>
          <Errors items={d.errors} />
        </>)}</Loaded>
    </>
  );
}
