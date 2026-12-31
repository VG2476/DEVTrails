import { useEffect, useRef, useState } from 'react';
import { Banknote, CloudLightning, Radar, Send, UserCheck } from 'lucide-react';
import { animate } from 'motion/react';
import { Link } from 'react-router-dom';
import { Count } from '../../components/common/Count';
import { useLive } from '../../context/live';
import { CLAIM, number, PAYOUT, rupees, time } from '../../utils/format';

const MOST = 14; // dots in the air at once; a big storm reports hundreds of things in a second

/** What one live event says, and which way it moves: [words, from step, to step]. */
function read(e, areas) {
  const place = areas.find((z) => z.pincode === String(e.pincode))?.area || e.pincode;
  if (e.type === 'dci') return [`${place} scored ${e.score}`, 0, 1];
  if (e.type === 'claims' && e.count) return [`${e.count} ${e.count === 1 ? 'claim' : 'claims'} opened in ${place}`, 1, 2];
  if (e.type === 'claims') return [e.status && CLAIM[e.status] ? `A claim is now: ${CLAIM[e.status][0].toLowerCase()}` : 'A claim was updated', e.status === 'approved' ? 1 : null, e.status === 'approved' ? 3 : null];
  if (e.type === 'payouts') return e.status === 'paid' ? ['A payout was paid', 3, 4] : [`A payout is now: ${(PAYOUT[e.status]?.[0] || 'updated').toLowerCase()}`, null, null];
  return null;
}

/** The path from weather to money. Its numbers come from the API, and a dot travels only when the server reports something. */
export function Flow({ d, zones }) {
  const { status, subscribe } = useLive(); const [log, setLog] = useState([]); const track = useRef(null); const areas = useRef([]); const air = useRef(0);
  useEffect(() => { areas.current = zones || []; });
  useEffect(() => {
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches; let id = 0; const runs = new Set();
    const send = (from, to) => {
      const box = track.current; if (calm || document.hidden || !box || air.current >= MOST) return;
      const steps = box.querySelectorAll('.flow-step'); const at = (el) => [el.offsetLeft + 27, el.offsetTop + 27]; const [x1, y1] = at(steps[from]); const [x2, y2] = at(steps[to]);
      const dot = document.createElement('i'); dot.className = 'flow-dot'; box.append(dot); air.current += 1;
      const run = animate(0, 1, { duration: 1.1, ease: 'easeInOut', onUpdate: (t) => { dot.style.transform = `translate(${x1 + (x2 - x1) * t}px, ${y1 + (y2 - y1) * t}px)`; dot.style.opacity = Math.min(1, t * 8, (1 - t) * 8); }, onComplete: () => { dot.remove(); air.current -= 1; runs.delete(run); steps[to].animate([{ filter: 'brightness(1.7)' }, { filter: 'none' }], 500); } });
      runs.add(run);
    };
    const stop = subscribe((e) => { const said = read(e, areas.current); if (!said) return; const [text, from, to] = said; id += 1; const key = id; setLog((all) => [{ key, text, at: new Date().toISOString() }, ...all].slice(0, 4)); if (from != null) send(from, to); });
    const box = track.current;
    return () => { stop(); runs.forEach((r) => r.stop()); box?.querySelectorAll('.flow-dot').forEach((x) => x.remove()); air.current = 0; };
  }, [subscribe]);

  const steps = [
    [Radar, zones ? zones.length : null, 'areas watched', '/heatmap'], [CloudLightning, d.open_events, 'disruptions open', '/heatmap'], [UserCheck, d.in_review, 'claims in review', '/fraud'],
    [Send, d.waiting, 'payouts on the way', '/payouts'], [Banknote, d.today.count, `paid today, ${rupees(d.today.payouts)}`, '/payouts?status=paid'],
  ];
  return (
    <section className="tile flow" data-kpi="flow">
      <div><h2>From weather to money</h2><p>A dot moves when the server reports something new.</p></div>
      <ol ref={track} className="flow-track">{steps.map(([Icon, n, what, to]) => <li key={what.split(',')[0]} className="flow-step"><Link to={to}><span className="flow-icon"><Icon aria-hidden /></span><span><Count className="flow-number" value={n} format={(v) => (v == null ? '–' : number(Math.round(v)))} /><span className="flow-what">{what}</span></span></Link></li>)}</ol>
      <div className="flow-log" role="log" aria-label="What just happened">{log.length ? <ul>{log.map((l) => <li key={l.key}><time>{time(l.at)}</time>{l.text}</li>)}</ul> : <p>{status === 'recorded' ? 'This is a recording, so nothing new arrives here.' : 'Nothing yet since you opened this page. Areas are checked every five minutes.'}</p>}</div>
    </section>
  );
}
