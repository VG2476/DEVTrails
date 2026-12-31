import { useState } from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import { staff } from '../api/client';
import { BoardList } from '../components/common/BoardList';
import { Badge, Button, Card, Cell, Facts, Loaded, PageTitle, Pager, Simulated, Stat, Stats, Tabs } from '../components/common/ui';
import { useToast } from '../context/live';
import { useAction, useData, useLastPage } from '../hooks/useData';
import { at, CAUSES, CLAIM, number, rupeesExact, titled } from '../utils/format';

const TABS = [['review', 'To review'], ['blocked', 'Blocked'], ['approved', 'Approved'], ['appeals', 'Appeals'], ['phones', 'Phone changes']];

function Decide({ path, id, reload, yes = 'Approve', no = 'Reject' }) {
  const [busy, run] = useAction(useToast());
  const user = useOutletContext();
  if (user.role !== 'admin') return <span className="text-xs">Admins decide</span>;
  const send = async (approve) => { if (await run(String(approve), () => staff.post(path, { approve }), approve ? 'Approved' : 'Rejected')) reload(); };
  return <span className="flex gap-2" data-id={id}><Button small busy={busy === 'true'} disabled={Boolean(busy)} onClick={() => send(true)}>{yes}</Button><Button small variant="outline" busy={busy === 'false'} disabled={Boolean(busy)} onClick={() => send(false)}>{no}</Button></span>;
}

const TINTS = ['#dff1ea', '#fdeedd', '#dcebf5'];

/** Claims to decide on, each sliding over the last, so one is in front at a time. */
const Cases = ({ items, reload }) => (
  <ul className="cases">{items.map((c, i) => { const score = c.fraud_score == null ? null : Math.round(c.fraud_score * 100); return (
    <li key={c.id} className="case" style={{ '--i': Math.min(i, 5), '--tint': TINTS[i % 3] }}>
      <div><strong>{c.worker}</strong><p>{CAUSES[c.cause]}, {c.area}. Trust {Math.round(c.gig_score)}</p><p className="case-sum">{rupeesExact(c.amount)}</p><Simulated when={c.is_simulated} /></div>
      <div><p>{c.reasons.join('. ') || 'No reason recorded'}</p><div className="case-meter" aria-hidden="true"><i style={{ width: `${score ?? 0}%` }} /></div><p>{score == null ? 'No fraud score' : `Fraud score ${score}%`}{c.fraud_source === 'rules' && ', rules only'}</p></div>
      <div><p className="mb-2">Decide by {at(c.review_due_at)}</p><Decide path={`/claims/${c.id}/review`} id={c.id} reload={reload} yes="Pay the rest" /></div>
    </li>); })}</ul>
);

function Claims({ status }) {
  const [page, setPage] = useState(1);
  const list = useData(`/claims?page=${page}&size=20&status=${status}`, { on: ['claims'] }); const moving = useLastPage(list.data, setPage);
  return (
    <Loaded from={list} empty={status === 'review' ? 'Nothing is waiting for review' : 'No claims here'} isEmpty={(d) => !d.items.length && !moving}>{(d) => (
      <>
        <BoardList name={status === 'review' ? 'cases' : 'claims'} label="Claims" items={d.items} board={status === 'review' ? (items) => <Cases items={items} reload={list.reload} /> : undefined} head={['Worker', 'Event', 'Amount', 'Fraud score', 'Why', status === 'review' ? 'Decide by' : 'Checked', '']}
          card={(c) => ({ title: c.worker, sub: `${CAUSES[c.cause]}, ${c.area}`, note: c.reasons.join('. ') || null, tags: <><Badge kind={CLAIM[c.status][1]}>{CLAIM[c.status][0]}</Badge><Simulated when={c.is_simulated} /></>, foot: c.fraud_score == null ? 'No fraud score' : `Fraud score ${Math.round(c.fraud_score * 100)}%${c.fraud_source === 'rules' ? ', rules only' : ''}`, value: rupeesExact(c.amount), tone: { success: 'good', danger: 'bad' }[CLAIM[c.status][1]] })} row={(c) => (
          <tr key={c.id}><Cell><span className="block font-medium">{c.worker}</span><span className="text-xs text-gray-500 dark:text-gray-400">Trust {Math.round(c.gig_score)}</span></Cell><Cell>{CAUSES[c.cause]}, {c.area}<span className="block"><Simulated when={c.is_simulated} /></span></Cell>
            <Cell>{rupeesExact(c.amount)}</Cell><Cell>{c.fraud_score == null ? '–' : `${Math.round(c.fraud_score * 100)}%`}{c.fraud_source === 'rules' && <span className="block text-xs">rules only</span>}</Cell><Cell className="max-w-xs">{c.reasons.join('. ') || '–'}</Cell><Cell className="whitespace-nowrap">{at(status === 'review' ? c.review_due_at : c.assessed_at)}</Cell>
            <Cell>{status === 'review' ? <Decide path={`/claims/${c.id}/review`} id={c.id} reload={list.reload} yes="Pay the rest" /> : <Badge kind={CLAIM[c.status][1]}>{CLAIM[c.status][0]}</Badge>}</Cell></tr>)} />
        <Pager data={d} onPage={setPage} />
      </>)}</Loaded>
  );
}

function Appeals() {
  const list = useData('/appeals', { on: ['claims'] });
  const answer = (a) => (a.status === 'open' ? <Decide path={`/appeals/${a.id}`} id={a.id} reload={list.reload} yes="Pay" /> : <Badge>{titled(a.status)}</Badge>);
  return <Loaded from={list} empty="No appeals">{(rows) => <BoardList name="appeals" label="Appeals" items={rows} head={['Worker', 'What they said', 'Why it was blocked', 'Answer by', '']}
    card={(a) => ({ title: a.worker, sub: `Said: ${a.reason}`, tags: `Blocked: ${a.reasons.join('. ')}`, foot: `Answer by ${at(a.due_at)}`, tone: 'warn', action: answer(a) })} row={(a) => (
    <tr key={a.id}><Cell>{a.worker}</Cell><Cell className="max-w-xs">{a.reason}</Cell><Cell className="max-w-xs">{a.reasons.join('. ')}</Cell><Cell className="whitespace-nowrap">{at(a.due_at)}</Cell><Cell>{answer(a)}</Cell></tr>)} />}</Loaded>;
}

function PhoneChanges() {
  const list = useData('/phone-changes');
  return <Loaded from={list} empty="No requests">{(rows) => <BoardList name="phones" label="Phone changes" items={rows} head={['Worker', 'From', 'To', 'Asked', '']} card={(p) => ({ title: p.worker, sub: `${p.phone} to ${p.new_phone}`, foot: `Asked ${at(p.created_at)}`, tone: 'info', action: <Decide path={`/phone-changes/${p.id}`} id={p.id} reload={list.reload} /> })} row={(p) => <tr key={p.id}><Cell>{p.worker}</Cell><Cell>{p.phone}</Cell><Cell>{p.new_phone}</Cell><Cell>{at(p.created_at)}</Cell><Cell><Decide path={`/phone-changes/${p.id}`} id={p.id} reload={list.reload} /></Cell></tr>} />}</Loaded>;
}

export default function Fraud() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') || 'review';
  const summary = useData('/fraud', { on: ['claims'] });
  return (
    <>
      <PageTitle title="Claims & fraud" text="A claim in review gets half at once and the rest within 48 hours, even if nobody looks at it. Missing location data alone never blocks anyone." figure={summary.data && { shape: 'text', value: number(summary.data.totals.review), label: 'Waiting for review' }} />
      <Loaded from={summary}>{(s) => <Stats><Stat label="Checked, 30 days" value={number(s.totals.checked)} /><Stat label="Approved" value={number(s.totals.approved)} kind="good" /><Stat label="Blocked" value={number(s.totals.blocked)} kind="bad" /></Stats>}</Loaded>
      <Card><div className="mb-4"><Tabs value={tab} onChange={(t) => setParams({ tab: t })} options={TABS} /></div>{tab === 'appeals' ? <Appeals /> : tab === 'phones' ? <PhoneChanges /> : <Claims key={tab} status={tab} />}</Card>
      <Loaded from={summary}>{(s) => (
        <div className="grid lg:grid-cols-2 gap-6">
          <Card title="Rules that fired, 30 days"><Loaded from={{ data: s.rules }} empty="None">{(rules) => <BoardList up name="rules" label="Rules" items={rules} id={(r) => r.rule + r.severity} head={['Rule', 'Effect', 'Times']} card={(r) => ({ title: titled(r.rule), tags: <Badge kind={r.severity === 'block' ? 'danger' : 'warning'}>{titled(r.severity)}</Badge>, foot: 'Times', value: r.count, tone: r.severity === 'block' ? 'bad' : 'warn', action: false })} row={(r) => <tr key={r.rule + r.severity}><Cell>{titled(r.rule)}</Cell><Cell><Badge kind={r.severity === 'block' ? 'danger' : 'warning'}>{titled(r.severity)}</Badge></Cell><Cell>{r.count}</Cell></tr>} />}</Loaded></Card>
          <Card title="Fraud model"><p className="text-sm mb-3">{s.model.trained_on}</p><Facts rows={[['Fraud caught in testing', `${(s.model.scores.test_recall * 100).toFixed(1)}%`], ['Flags that were right', `${(s.model.scores.test_precision * 100).toFixed(1)}%`], ['Honest claims flagged', `${(s.model.scores.honest_flagged * 100).toFixed(2)}%`], ['Average live score', s.model.live_average ?? '–'], ['Change since training', s.model.drift == null ? 'Too few claims to tell' : <Badge key="d" kind={s.model.drift_high ? 'warning' : 'success'}>{s.model.drift}{s.model.drift_high ? ', retrain soon' : ', normal'}</Badge>]]} /></Card>
        </div>)}</Loaded>
    </>
  );
}
