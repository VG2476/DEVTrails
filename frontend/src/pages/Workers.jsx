import { useCallback, useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import { staff } from '../api/client';
import { DragBoard } from '../components/common/DragBoard';
import { Foil } from '../components/common/Foil';
import { BoardList } from '../components/common/BoardList';
import { ClaimList, EarningsBars } from '../components/common/records';
import { Badge, Button, Card, Cell, Drawer, Facts, Input, Loaded, PageTitle, Pager, Select, Table, ViewSwitch } from '../components/common/ui';
import { useToast } from '../context/live';
import { useAction, useData, useLastPage } from '../hooks/useData';
import { useView } from '../hooks/useView';
import { date, initials, number, LANGUAGES, PLANS, rupees, SHIFTS, titled } from '../utils/format';

const STEP = { x: 276, y: 188 };
const statusName = (w) => (w.status === 'held' ? 'On hold' : titled(w.status));

/** Everyone on this page as a card. Drag in any direction; the board has no edges. */
const People = ({ items, onOpen }) => (
  <div className="people"><DragBoard items={items} id={(w) => w.id} columns={5} step={STEP} label="Workers. Drag, or use the arrow keys, to move the board">{(w, copy) => (
    <button type="button" className="person" data-plan={w.plan || undefined} tabIndex={copy ? -1 : undefined} onClick={() => onOpen(w.id)}>
      <span><strong>{w.name}</strong><span>{w.area}, {w.city}</span></span>
      <span className="person-foot"><span>{w.plan ? PLANS[w.plan] : 'No cover'}<br />{w.status === 'active' ? `Trust ${Math.round(w.gig_score)}` : statusName(w)}</span><b>{rupees(w.total_paid)}<span className="block font-normal">paid</span></b></span>
    </button>)}</DragBoard></div>
);

function WorkerDetail({ id, onClose, onChanged }) {
  const worker = useData(`/workers/${id}`, { on: ['claims', 'payouts'] });
  const user = useOutletContext();
  const [busy, run] = useAction(useToast());
  return (
    <Drawer title={worker.data?.name || 'Worker'} onClose={onClose}><Loaded from={worker}>{(w) => (
      <div className="space-y-6">
        <div className="-m-5 -mt-7"><Foil plan={w.policy ? PLANS[w.policy.plan].split(' ')[1] : 'Basic'} name={w.name} title={w.policy ? w.policy.name : 'No cover this week'} pct={w.policy?.coverage_pct ?? 0} /></div>
        {w.status !== 'active' && <div className="alert-banner warning p-3 rounded-lg text-sm flex justify-between items-center gap-3"><span>This account is {w.status === 'held' ? 'on hold for a sign-up check' : w.status}.</span>{user.role === 'admin' && <Button small busy={busy} onClick={async () => { if (await run('release', () => staff.post(`/workers/${id}/release`), 'Account released')) { worker.reload(); onChanged(); } }}>Release</Button>}</div>}
        <Facts rows={[['Phone', w.phone], ['UPI ID', w.upi], ['Platform', titled(w.platform)], ['Shift', SHIFTS[w.shift]], ['Language', LANGUAGES[w.language]], ['Areas', w.areas.map((a) => `${a.area} (${a.pincode})`).join(', ')], ['Joined', date(w.joined)], ['Trust score', `${w.gig_score} of 100`], ['Usual daily earnings', rupees(w.baseline)], ['Total paid', `${rupees(w.total_paid)} over ${w.claims} claims`],
          ['Cover', w.policy ? `${w.policy.name}, ${w.policy.started ? `until ${date(w.policy.covers_until)}` : `starts ${date(w.policy.covers_from)}`}` : 'None']]} />
        <div><h3 className="text-sm mb-2">Earnings, last 7 days</h3><EarningsBars data={w.earnings} /></div>
        <div><h3 className="text-sm mb-2">This week&apos;s prices</h3><BoardList name="prices" label="Prices" items={w.quotes} id={(q) => q.plan} head={['Plan', 'Covers', 'Usual', 'Discount', 'Price']} card={(q) => ({ title: q.name, sub: `Covers ${q.coverage_pct}%`, foot: `Usual ${rupees(q.base_price)}, ${q.discount_pct}% off`, value: rupees(q.price), tone: q.plan })} row={(q) => <tr key={q.plan}><Cell>{q.name}</Cell><Cell>{q.coverage_pct}%</Cell><Cell>{rupees(q.base_price)}</Cell><Cell>{q.discount_pct}%</Cell><Cell className="font-semibold">{rupees(q.price)}</Cell></tr>} /></div>
        <div><h3 className="text-sm mb-2">Claims</h3><ClaimList claims={w.history} /></div>
      </div>)}</Loaded></Drawer>
  );
}

export default function Workers() {
  const [params, setParams] = useSearchParams();
  const [filters, setFilters] = useState({ q: '', city: '', plan: '', status: '', page: 1 });
  const [text, setText] = useState('');
  useEffect(() => { const t = setTimeout(() => setFilters((f) => (f.q === text.trim() ? f : { ...f, q: text.trim(), page: 1 })), 300); return () => clearTimeout(t); }, [text]);
  const query = new URLSearchParams({ page: filters.page, size: 20, ...Object.fromEntries(['q', 'city', 'plan', 'status'].filter((k) => filters[k]).map((k) => [k, filters[k]])) });
  const list = useData(`/workers?${query}`); const moving = useLastPage(list.data, (page) => setFilters({ ...filters, page }));
  const set = (key) => (e) => setFilters({ ...filters, [key]: e.target.value, page: 1 });
  const everyone = useData('/workers?page=1&size=20', { every: 1e8 });
  const [view, setView] = useView('workers', 'board');
  const close = useCallback(() => setParams({}), [setParams]);
  return (
    <>
      <PageTitle title="Workers" text="Everyone registered, with their cover and payouts. Open a card for the full story." figure={everyone.data && { shape: 'text', value: number(everyone.data.total), label: 'Workers registered' }} />
      <Card>
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-[220px]"><Search className="absolute left-3 top-2.5 w-4 h-4 text-gray-400" aria-hidden /><Input value={text} onChange={(e) => setText(e.target.value)} aria-label="Search workers" placeholder="Name, phone, area or pincode" className="pl-9" /></div>
          <Select aria-label="City" value={filters.city} onChange={set('city')}><option value="">All cities</option>{['Bengaluru', 'Chennai', 'Delhi', 'Mumbai'].map((c) => <option key={c}>{c}</option>)}</Select>
          <Select aria-label="Plan" value={filters.plan} onChange={set('plan')}><option value="">All plans</option>{Object.entries(PLANS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
          <Select aria-label="Status" value={filters.status} onChange={set('status')}><option value="">Any status</option><option value="active">Active</option><option value="held">On hold</option><option value="suspended">Suspended</option></Select>
          <ViewSwitch value={view} onChange={setView} options={[['board', 'Board'], ['table', 'Table']]} />
        </div>
        <Loaded from={list} empty="No workers match" isEmpty={(d) => !d.items.length && !moving}>{(d) => (
          <>
            {view === 'board' ? <People items={d.items} onOpen={(open) => setParams({ open })} /> : <Table head={['Worker', 'Area', 'Platform', 'Plan', 'Trust', 'Claims', 'Paid', 'Status']}>{d.items.map((w) => (
              <tr key={w.id}><Cell><button type="button" onClick={() => setParams({ open: w.id })} className="flex items-center gap-3 text-left group"><span className="w-9 h-9 rounded-full bg-[#cdeee0] text-[#0c2540] text-xs font-bold flex items-center justify-center shrink-0">{initials(w.name)}</span><span><span className="block font-medium group-hover:underline">{w.name}</span><span className="block text-xs text-gray-500 dark:text-gray-400">{w.phone}</span></span></button></Cell>
                <Cell>{w.area}, {w.city}</Cell><Cell>{titled(w.platform)}</Cell><Cell>{w.plan ? <span className={`tier-badge ${w.plan}`}>{PLANS[w.plan]}</span> : 'No cover'}</Cell><Cell>{Math.round(w.gig_score)}</Cell><Cell>{w.claims}</Cell><Cell>{rupees(w.total_paid)}</Cell><Cell><Badge kind={w.status === 'active' ? 'success' : 'warning'}>{statusName(w)}</Badge></Cell></tr>))}</Table>}
            <Pager data={d} onPage={(page) => setFilters({ ...filters, page })} />
          </>)}</Loaded>
      </Card>
      {params.get('open') && <WorkerDetail id={params.get('open')} onClose={close} onChanged={list.reload} />}
    </>
  );
}
