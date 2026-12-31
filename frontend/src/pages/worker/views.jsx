import { useEffect, useState } from 'react';
import { MapPin } from 'lucide-react';
import { ClaimList, EarningsBars } from '../../components/common/records';
import { Badge, Button, Card, Facts, Loaded } from '../../components/common/ui';
import { useToast } from '../../context/live';
import { useAction, useData } from '../../hooks/useData';
import { at, date, rupees, severity, SHIFTS, titled } from '../../utils/format';

const cover = (p) => (!p ? 'No cover. Send RENEW in chat.' : p.started ? `${p.name}, until ${at(p.covers_until)}` : `${p.name}, starts ${at(p.covers_from)}`);

/** A random number kept in this browser. It says nothing about the phone, only that two accounts use the same one. */
function deviceId() {
  let id = localStorage.getItem('gk.device');
  if (!id) { id = crypto.randomUUID(); localStorage.setItem('gk.device', id); }
  return id;
}

/** Shares the phone's location every five minutes, only while the worker is on shift with the page open. */
function useLocation(client, on) {
  const [place, setPlace] = useState(null);
  useEffect(() => {
    if (!on) return undefined;
    if (!navigator.geolocation) { queueMicrotask(() => setPlace({ error: "This phone can't share its location." })); return undefined; }
    const share = () => navigator.geolocation.getCurrentPosition(
      ({ coords }) => client.post('/me/location', { lat: coords.latitude, lng: coords.longitude, device: deviceId() }).then(setPlace).catch((e) => setPlace({ error: e.message })),
      () => setPlace({ error: 'Location is off. You are still covered in your registered areas.' }), { enableHighAccuracy: true, timeout: 20000 });
    share();
    const timer = setInterval(share, 5 * 60 * 1000);
    return () => clearInterval(timer);
  }, [client, on]);
  return on ? place : null;
}

export function StatusView({ client, canWork }) {
  const status = useData('/me/status', { client });
  const [busy, run] = useAction(useToast());
  const working = Boolean(status.data?.working);
  const place = useLocation(client, Boolean(canWork && working));
  const toggle = async () => { if (await run('work', () => client.post(working ? '/me/stop' : '/me/start'), working ? 'Shift ended' : 'Shift started')) status.reload(); };
  return <Loaded from={status}>{(s) => (
    <>
      <Card title={`${s.area.area} now`}><div className="flex items-center gap-3"><span className="text-4xl font-bold">{s.score.score}</span><Badge kind={severity(s.score.score)[2]}>{severity(s.score.score)[0]} disruption</Badge></div><p className="text-sm mt-2">If this gets high enough during your shift, you&apos;re paid automatically. You don&apos;t need to claim.</p></Card>
      {canWork && <Card title={working ? 'You are on shift' : 'Start your shift'}><Button className="w-full" variant={working ? 'secondary' : 'primary'} busy={Boolean(busy)} onClick={toggle}>{working ? 'End shift' : 'Start work'}</Button>
        {working && <p className="text-sm mt-3 flex gap-2"><MapPin className="w-4 h-4 mt-0.5 shrink-0" aria-hidden />{!place ? 'Finding your location…' : place.error || (place.area ? `You're in ${place.area}. Keep this page open to stay covered there.` : "You're outside the areas we cover.")}</p>}</Card>}
      <Card title="Your cover"><Facts rows={[['Plan', cover(s.policy)], ['Shift', SHIFTS[s.shift]]]} /></Card>
    </>)}</Loaded>;
}

export function HistoryView({ client }) {
  const history = useData('/me/history', { client });
  return <Card title="Your claims and payouts"><Loaded from={history}>{(rows) => <ClaimList claims={rows} />}</Loaded></Card>;
}

export function ProfileView({ client }) {
  const profile = useData('/me/profile', { client });
  return <Loaded from={profile}>{(p) => (
    <>
      <Card title={p.name}><Facts rows={[['Cover', cover(p.policy)], ['Areas', p.areas.map((a) => a.area).join(', ')], ['Platform', titled(p.platform)], ['Shift', SHIFTS[p.shift]], ['Trust score', `${p.gig_score} of 100`], ['Usual daily earnings', rupees(p.baseline)], ['Total paid to you', rupees(p.total_paid)], ['Member since', date(p.joined)]]} /></Card>
      <Card title="Earnings, last 7 days"><EarningsBars data={p.earnings} /></Card>
    </>)}</Loaded>;
}
