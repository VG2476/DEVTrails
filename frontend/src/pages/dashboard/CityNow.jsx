import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Guard } from '../../components/common/Guard';
import { Loaded, ViewSwitch } from '../../components/common/ui';
import { useLive } from '../../context/live';
import { severity, time } from '../../utils/format';
import { cityPlan } from './cityPlan';

const City3D = lazy(() => import('./City3D'));
let able; // asked once: can this browser draw it at all?
const canDraw = () => { if (able === undefined) { try { const gl = document.createElement('canvas').getContext('webgl2'); able = Boolean(gl); gl?.getExtension('WEBGL_lose_context')?.loseContext(); } catch { able = false; } } return able; };

const Area = ({ z, className = '', ...rest }) => <Link to={`/heatmap?area=${z.pincode}`} className={`city-area ${className}`} style={{ '--c': severity(z.score)[1] }} {...rest}><i />{z.area} <b>{z.score ?? '–'}</b></Link>;
const Flat = ({ zones }) => <div className="city-flat">{zones.map((z) => <Area key={z.pincode} z={z} />)}</div>;

function Scene({ zones }) {
  const [city, setCity] = useState(''); const [hover, setHover] = useState(-1); const [ping, setPing] = useState(null); const [seen, setSeen] = useState(true); const [ready, setReady] = useState(false);
  const box = useRef(null); const labels = useRef(new Map()); const go = useNavigate(); const { subscribe } = useLive();
  const plan = useMemo(() => cityPlan(zones), [zones]);
  // A ring spreads from an area at the moment the server reports a new score for it.
  useEffect(() => subscribe((e) => { if (e.type === 'dci' && e.pincode) setPing({ pincode: String(e.pincode) }); }), [subscribe]);
  useEffect(() => { const w = new IntersectionObserver(([x]) => setSeen(x.isIntersecting)); w.observe(box.current); return () => w.disconnect(); }, []);
  const label = (key) => (el) => { labels.current.set(key, el); return () => labels.current.delete(key); };
  const onReady = useCallback(() => setReady(true), []);
  const near = plan.areas[hover]; const shown = city ? plan.areas.filter((a) => a.city === city) : near ? [near] : [];
  return (
    <div ref={box} className="city-stage" data-ready={ready || undefined}>
      <Suspense fallback={null}><City3D plan={plan} city={city} hover={hover} setHover={setHover} labels={labels} ping={ping} seen={seen} onReady={onReady} onOpen={(pin) => go(`/heatmap?area=${pin}`)} /></Suspense>
      {!city && plan.cities.map((c) => <span key={c.name} ref={label(`c:${c.name}`)} className="city-name" aria-hidden="true">{c.name}</span>)}
      {shown.map((a) => <div key={a.pincode} ref={label(a.pincode)} className="city-pin"><Area z={a} className={city ? '' : 'pointer-events-none'} tabIndex={city ? undefined : -1} /></div>)}
      <div className="city-pick"><ViewSwitch label="Look at" value={city} onChange={setCity} options={[['', 'All'], ...plan.cities.map((c) => [c.name, c.name])]} /></div>
    </div>
  );
}

export function CityNow({ zones, open }) {
  const drawn = canDraw();
  return (
    <section className="tile city-now" data-kpi="city" data-live={(drawn && zones.data) ? '' : undefined}>
      <div className="city-words"><h2>{open ? `${open} ${open === 1 ? 'disruption' : 'disruptions'} open` : 'No disruption open'}</h2>
        <p>One building for each registered worker. The colour is the area&apos;s score.</p></div>
      <Loaded from={zones} empty="No areas set up">{(list) => (drawn ? <Guard instead={<Flat zones={list} />}><Scene zones={list} /></Guard> : <Flat zones={list} />)}</Loaded>
      {zones.data?.length > 0 && <div className="city-key">{[20, 50, 70, 90].map((s) => <span key={s}><i style={{ background: severity(s)[1] }} />{severity(s)[0]}</span>)}<span>Checked {time(zones.data.reduce((a, z) => (z.checked_at > a ? z.checked_at : a), ''))}</span></div>}
    </section>
  );
}
