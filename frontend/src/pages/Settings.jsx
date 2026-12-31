import { useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { staff } from '../api/client';
import { Foil } from '../components/common/Foil';
import { BoardList } from '../components/common/BoardList';
import { Badge, Button, Card, Cell, Field, Input, Loaded, PageTitle, Select } from '../components/common/ui';
import { useToast } from '../context/live';
import { useAction, useData } from '../hooks/useData';
import { at, date } from '../utils/format';

function Rules({ saved, reload, admin }) {
  const [s, setS] = useState(saved);
  const [busy, run] = useAction(useToast());
  const plan = (i, key) => (e) => setS({ ...s, plans: s.plans.map((p, j) => (j === i ? { ...p, [key]: e.target.value } : p)) });
  const price = (p, i) => <Input type="number" min="1" max="1000" step="1" required aria-label={`${p.name} price`} value={p.weekly_price} onChange={plan(i, 'weekly_price')} className="!w-28" />;
  const cover = (p, i) => <Input type="number" min="1" max="100" required aria-label={`${p.name} cover`} value={p.coverage_pct} onChange={plan(i, 'coverage_pct')} className="!w-28" />;
  const save = async (e) => {
    e.preventDefault();
    const body = { trigger_score: Number(s.trigger_score), loss_ratio_alert: Number(s.loss_ratio_alert), city_baseline: Object.fromEntries(Object.entries(s.city_baseline).map(([k, v]) => [k, Number(v)])), plans: s.plans.map((p) => ({ code: p.code, weekly_price: Number(p.weekly_price), coverage_pct: Number(p.coverage_pct) })) };
    if (await run('save', () => staff.put('/settings', body), 'Settings saved')) reload();
  };
  return (
    <form onSubmit={save}><fieldset disabled={!admin} className="space-y-6 min-w-0">
      <Card title="Plans"><BoardList up name="plans" label="Plans" items={s.plans} id={(p) => p.code} head={['Plan', 'Weekly price (₹)', 'Pays up to (% of daily earnings)']} row={(p, i) => <tr key={p.code}><Cell>{p.name}</Cell><Cell>{price(p, i)}</Cell><Cell>{cover(p, i)}</Cell></tr>}
        board={(plans) => <div className="plan-cards">{plans.map((p, i) => <div key={p.code}><Foil plan={p.name.split(' ').at(-1)} name={p.name} title={`₹${p.weekly_price || 0} a week`} pct={p.coverage_pct || 0} note="of daily earnings" /><div className="flex gap-4 px-3"><Field label="Weekly price (₹)">{price(p, i)}</Field><Field label="Pays up to (%)">{cover(p, i)}</Field></div></div>)}</div>} /><p className="text-xs mt-3">New prices apply from the next purchase. Cover already bought doesn&apos;t change.</p></Card>
      <Card title="Rules"><div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Field label="Score that starts cover (30–95)"><Input type="number" min="30" max="95" required value={s.trigger_score} onChange={(e) => setS({ ...s, trigger_score: e.target.value })} /></Field>
        <Field label="Warn when payouts pass this % of premiums"><Input type="number" min="10" max="200" required value={s.loss_ratio_alert} onChange={(e) => setS({ ...s, loss_ratio_alert: e.target.value })} /></Field>
        {Object.entries(s.city_baseline).map(([city, v]) => <Field key={city} label={`${city}: usual daily earnings for new workers (₹)`}><Input type="number" min="100" max="5000" required value={v} onChange={(e) => setS({ ...s, city_baseline: { ...s.city_baseline, [city]: e.target.value } })} /></Field>)}
      </div></Card>
      {admin && <Button type="submit" busy={busy === 'save'}>Save changes</Button>}
    </fieldset></form>
  );
}

function Calendar({ admin }) {
  const list = useData('/calendar');
  const [busy, run] = useAction(useToast());
  const add = async (e) => { e.preventDefault(); const form = e.target; if (await run('add', () => staff.post('/calendar', Object.fromEntries(new FormData(form))), 'Date added')) { form.reset(); list.reload(); } };
  const type = (r) => <Badge kind={r.kind === 'festival' ? 'info' : 'warning'}>{r.kind === 'festival' ? 'Festival' : 'Known in advance'}</Badge>;
  const dates = (r) => `${date(r.start_date)}${r.end_date !== r.start_date ? ` to ${date(r.end_date)}` : ''}`;
  const remove = (r) => admin && <Button small variant="outline" busy={busy === r.id} onClick={async () => { if (await run(r.id, () => staff.delete(`/calendar/${r.id}`), 'Date removed')) list.reload(); }}>Remove</Button>;
  return (
    <Card title="Calendar"><p className="text-sm mb-4">Festival weeks are left out of a worker&apos;s usual earnings. Events known in advance, such as an announced strike, aren&apos;t covered.</p>
      <Loaded from={list} empty="No dates yet">{(rows) => <BoardList name="calendar" label="Calendar" items={rows} head={['Name', 'Type', 'City', 'Dates', '']} card={(r) => ({ title: r.name, sub: r.city === '*' ? 'All cities' : r.city, tags: type(r), foot: dates(r), tone: r.kind === 'festival' ? 'info' : 'warn', action: remove(r) })} row={(r) => <tr key={r.id}><Cell>{r.name}</Cell><Cell>{type(r)}</Cell><Cell>{r.city === '*' ? 'All' : r.city}</Cell><Cell>{dates(r)}</Cell><Cell>{remove(r)}</Cell></tr>} />}</Loaded>
      {admin && <form onSubmit={add} className="flex flex-wrap items-end gap-3 mt-4"><Field label="Name"><Input name="name" required minLength={2} maxLength={120} /></Field><Field label="Type"><Select name="kind"><option value="festival">Festival</option><option value="scheduled">Known in advance</option></Select></Field><Field label="City"><Select name="city"><option value="*">All</option>{['Bengaluru', 'Chennai', 'Delhi', 'Mumbai'].map((c) => <option key={c}>{c}</option>)}</Select></Field><Field label="From"><Input name="start_date" type="date" required /></Field><Field label="To"><Input name="end_date" type="date" required /></Field><Button type="submit" busy={busy === 'add'}>Add</Button></form>}
    </Card>
  );
}

function FailedJobs({ admin }) {
  const list = useData('/jobs/dead');
  const [busy, run] = useAction(useToast());
  const again = (j) => admin && <Button small busy={busy === j.id} onClick={async () => { if (await run(j.id, () => staff.post(`/jobs/${j.id}/retry`), 'Job queued again')) list.reload(); }}>Try again</Button>;
  return <Card title="Failed jobs"><Loaded from={list} empty="None. A job lands here after five failed tries.">{(rows) => <BoardList up name="jobs" label="Failed jobs" items={rows} head={['Job', 'Problem', 'Tries', 'Last try', '']} card={(j) => ({ title: j.job, sub: j.last_error, foot: `Last try ${at(j.updated_at)}`, value: `${j.attempts} tries`, tone: 'bad', action: again(j) })} row={(j) => <tr key={j.id}><Cell>{j.job}</Cell><Cell className="max-w-sm break-words">{j.last_error}</Cell><Cell>{j.attempts}</Cell><Cell>{at(j.updated_at)}</Cell><Cell>{again(j)}</Cell></tr>} />}</Loaded></Card>;
}

function Activity({ list }) {
  return <Card title="Recent admin activity"><Loaded from={list} empty="Nothing yet">{(rows) => <ul className="text-sm space-y-2 max-h-64 overflow-y-auto">{rows.map((r, i) => <li key={i}><span className="text-gray-500 dark:text-gray-400">{at(r.created_at)}</span> {r.action.replaceAll('_', ' ')} <span className="text-xs break-all">{r.detail}</span></li>)}</ul>}</Loaded></Card>;
}

export default function Settings() {
  const admin = useOutletContext().role === 'admin';
  const settings = useData('/settings', { every: 1e8 }); const activity = useData(admin ? '/activity' : null);
  return (
    <>
      <PageTitle title="Settings" text={admin ? 'Changes are saved in the database and used from the next check.' : 'Visitors can look but not change anything.'} figure={settings.data && { shape: 'ring', value: settings.data.trigger_score, fill: settings.data.trigger_score, label: 'Score that starts cover' }} />
      <Loaded from={settings}>{(s) => <Rules saved={s} reload={() => { settings.reload(); activity.reload(); }} admin={admin} />}</Loaded>
      <Calendar admin={admin} /><FailedJobs admin={admin} />{admin && <Activity list={activity} />}
    </>
  );
}
