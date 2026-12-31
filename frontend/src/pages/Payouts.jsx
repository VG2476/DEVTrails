import { Fragment, useCallback, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import { staff } from '../api/client';
import { Odometer } from '../components/common/Odometer';
import { BoardList } from '../components/common/BoardList';
import { Badge, Button, Cell, Input, Loaded, PageTitle, Pager, Simulated, Tabs } from '../components/common/ui';
import { useToast } from '../context/live';
import { useAction, useData, useLastPage } from '../hooks/useData';
import { at, CAUSES, PAYOUT, rupees, rupeesExact, titled } from '../utils/format';
import { Inspector } from './payouts/Inspector';
import { Lifecycle } from './payouts/Lifecycle';
import { Matrix } from './payouts/Matrix';
import { StatusMark } from './payouts/StatusMark';

const TABS = [['', 'All'], ['paid', 'Paid'], ['retrying', 'Trying again'], ['on_hold', 'On hold'], ['lapsed', 'Lapsed']];
const CAN_RETRY = ['on_hold', 'retrying', 'lapsed'];
const TONE = { success: 'good', warning: 'warn', danger: 'bad', info: 'info' };
const HEAD = ['Worker', 'Cause', 'Amount', 'Status', 'Time', 'Reference', ''];

/** A row, and under it the facts that don't fit in the columns. */
function Row({ p, i, near, setNear, onOpen, again }) {
  const [more, setMore] = useState(false); const more_ = `more-${p.id}`;
  const facts = [['Saved', at(p.created_at)], ['Paid', at(p.paid_at)], ['Tries', p.attempts], ['Gateway', p.gateway ? titled(p.gateway) : '–'], ['City', p.city], p.hold_until && ['Held until', at(p.hold_until)]].filter(Boolean);
  return (
    <Fragment>
      <tr className="pay-row" data-status={p.status} data-near={near === p.id || undefined} style={{ '--i': i }} onPointerEnter={() => setNear(p)} onPointerLeave={() => setNear(null)}>
        <Cell><span className="flex items-center gap-2"><button type="button" className="pay-more" aria-label={`More about ${p.worker}`} aria-expanded={more} aria-controls={more_} onClick={() => setMore(!more)}><ChevronDown aria-hidden /></button><span><span className="block font-medium">{p.worker}</span><span className="text-xs text-gray-500 dark:text-gray-400">{p.upi_id}</span></span></span></Cell><Cell>{CAUSES[p.cause]}, {p.area}</Cell><Cell>{rupeesExact(p.amount)}{p.part === 'balance' && <span className="block text-xs">second half</span>}</Cell>
        <Cell><span className="flex gap-1"><Badge kind={PAYOUT[p.status][1]}>{PAYOUT[p.status][0]}</Badge><Simulated when={p.is_simulated} /></span>{p.status !== 'paid' && p.last_error && <span className="block text-xs mt-1 max-w-[200px]">{p.last_error}</span>}</Cell>
        <Cell className="whitespace-nowrap">{at(p.paid_at || p.created_at)}</Cell><Cell className="text-xs break-all min-w-[7rem]">{p.gateway_ref || '–'}</Cell>
        <Cell><span className="flex gap-2"><Button variant="outline" small onClick={(e) => onOpen(p, e.currentTarget.closest('tr').getBoundingClientRect())}>History</Button>{again(p)}</span></Cell></tr>
      {more && <tr className="pay-extra" id={more_}><td colSpan={HEAD.length}><dl>{facts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></td></tr>}
    </Fragment>
  );
}

export default function Payouts() {
  const [params, setParams] = useSearchParams(); const [from, setFrom] = useState(null); const [near, setNear] = useState(null); const user = useOutletContext();
  const status = params.get('status') || '', q = params.get('q') || '', page = Math.min(10000, Math.max(1, Math.trunc(params.get('page')) || 1)), open = params.get('open');
  const go = (next) => setParams(Object.fromEntries(Object.entries({ status, q, page: 1, ...next }).filter(([, v]) => v && v !== 1)));
  const query = `${status && `&status=${status}`}${q && `&q=${encodeURIComponent(q)}`}`;
  const list = useData(`/payouts?page=${page}&size=20${query}`, { on: ['payouts'] }); const moving = useLastPage(list.data, (n) => go({ page: n }));
  const [busy, run] = useAction(useToast());
  const retry = async (id) => { if (await run(id, () => staff.post(`/payouts/${id}/retry`), 'Payout queued')) list.reload(); };
  const show = (p, rect) => { setFrom({ item: p, rect }); setParams((now) => { const next = new URLSearchParams(now); next.set('open', p.id); return next; }); };
  const close = useCallback(() => setParams((now) => { const next = new URLSearchParams(now); next.delete('open'); return next; }), [setParams]);
  const total = (name) => list.data?.by_status[name] || { count: 0, amount: 0 }; const both = (a, b) => ({ count: a.count + b.count, amount: a.amount + b.amount });
  const again = (p, tab) => user.role === 'admin' && CAN_RETRY.includes(p.status) && <Button small tabIndex={tab} busy={busy === p.id} onClick={() => retry(p.id)}>Send again</Button>;
  return (
    <>
      <PageTitle title="Payouts" text="A payout is saved before it is sent, and one claim can never be paid twice." figure={list.data && { shape: 'text', value: rupees(total('paid').amount), label: `Paid so far, in ${total('paid').count} payouts` }} />
      <div className="pay-kpis">{[['sending', 'On the way', both(total('queued'), total('sending'))], ...['retrying', 'on_hold', 'lapsed'].map((k) => [k, PAYOUT[k][0], total(k)])].map(([k, label, t]) => <section key={k} className="tile" data-status={k} data-some={t.count > 0 || undefined}><div><h2>{label}</h2><Odometer>{rupees(t.amount)}</Odometer><p>{t.count} {t.count === 1 ? 'payout' : 'payouts'}</p></div><StatusMark status={k} /></section>)}</div>
      <div className="pay-top"><Lifecycle totals={total} status={status} near={near?.status} onPick={Object.fromEntries(TABS.slice(1).map(([k]) => [k, () => go({ status: status === k ? '' : k })]))} /><Matrix query={query} near={near?.id} onNear={setNear} onOpen={show} /></div>
      <section className="card p-5" aria-label="All payouts">
        <div className="flex flex-wrap justify-between gap-3 mb-4"><Tabs value={status} onChange={(v) => go({ status: v })} options={TABS} />
          <form onSubmit={(e) => { e.preventDefault(); go({ q: new FormData(e.target).get('q').trim() }); }}><Input key={q} name="q" defaultValue={q} aria-label="Search payouts" placeholder="Worker or reference, then Enter" className="sm:!w-72" /></form></div>
        <Loaded from={list} empty="No payouts here" isEmpty={(d) => !d.items.length && !moving}>{(d) => (
          <>
            <BoardList key={d.page + query} name="payouts" label="Payouts" items={d.items} head={HEAD} row={(p, i) => <Row key={p.id} p={p} i={i} near={near?.id} setNear={setNear} onOpen={show} again={again} />}
              card={(p) => ({ title: p.worker, sub: `${CAUSES[p.cause]}, ${p.area}`, tags: <><Badge kind={PAYOUT[p.status][1]}>{PAYOUT[p.status][0]}</Badge><Simulated when={p.is_simulated} /></>, foot: <>{at(p.paid_at || p.created_at)}{p.part === 'balance' && <><br />second half</>}</>, value: rupeesExact(p.amount), tone: TONE[PAYOUT[p.status][1]], onOpen: (rect) => show(p, rect), action: user.role === 'admin' && CAN_RETRY.includes(p.status) ? (tab) => again(p, tab) : undefined })} />
            <Pager data={d} onPage={(n) => go({ page: n })} />
          </>)}</Loaded>
      </section>
      {open && <Inspector key={open} id={open} item={from?.item.id === open ? from.item : list.data?.items.find((p) => p.id === open)} from={from?.item.id === open ? from.rect : null} onClose={close} action={(p) => { const b = again(p); return b && <div className="mt-4">{b}</div>; }} />}
    </>
  );
}
