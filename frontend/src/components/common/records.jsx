import { CAUSES, CLAIM, date, day, rupees, rupeesExact } from '../../utils/format';
import { Badge, Empty, Simulated } from './ui';

const hours = (minutes) => `${+(minutes / 60).toFixed(1)} h`;

/** A worker's claims in plain words, used by admins and by workers themselves. */
export const ClaimList = ({ claims }) => (claims.length === 0 ? <Empty>No claims yet</Empty> : (
  <ul className="space-y-3">{claims.map((c) => (
    <li key={c.id} className="rounded-lg border border-gray-200 dark:border-gray-700 p-3 text-sm">
      <div className="flex flex-wrap justify-between gap-2"><span className="font-medium">{CAUSES[c.cause]} in {c.area}</span><span className="flex gap-1"><Badge kind={CLAIM[c.status][1]}>{CLAIM[c.status][0]}</Badge><Simulated when={c.is_simulated} /></span></div>
      <p className="mt-1">{date(c.claim_date)}. {c.status !== 'open' && c.lost_minutes > 0 && `Lost ${hours(c.lost_minutes)} of a ${hours(c.shift_minutes)} shift.`} {c.paid > 0 ? <b>{rupeesExact(c.paid)} paid.</b> : c.on_hold ? 'Payment is on hold; check the UPI ID.' : ''}</p>
      {c.reasons.length > 0 && <p className="mt-1 text-xs">{c.reasons.join('. ')}</p>}
      {c.reference && <p className="mt-1 text-xs font-mono break-all">{c.reference}</p>}
    </li>))}</ul>));

export const EarningsBars = ({ data }) => {
  const top = Math.max(1, ...data.map((d) => d.amount));
  return data.length === 0 ? <p className="text-sm">No working days recorded this week.</p> : (
    <ul className="space-y-1.5">{data.map((d) => <li key={d.day} className="flex items-center gap-3 text-xs"><span className="w-14 shrink-0">{day(d.day)}</span><span className="flex-1"><span className="block h-3 rounded-r bg-[#2a78d6] dark:bg-[#3987e5]" style={{ width: `${(100 * d.amount) / top}%` }} /></span><span className="w-16 text-right">{rupees(d.amount)}</span></li>)}</ul>);
};
