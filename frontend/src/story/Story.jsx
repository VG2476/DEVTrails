import { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Foil } from '../components/common/Foil';
import { Mark } from '../components/common/Mark';
import { Board } from './Board';
import { Day } from './Day';
import { rideBy } from './ride';
import { createScene } from './scene';
import { findStops, nextStop } from './stops';
import { Street } from './Street';
import { clamp, look, scoreAt } from './timeline';
import './story.css';

const CHAPTERS = ['Rain stops work', 'What the rider can’t see', 'When cover starts', 'One afternoon', 'The checks', 'Follow the money', 'Your cover', 'Look around'];
const SIGNALS = [['Rain and wind', 100], ['App outages', 90], ['Strikes and curfews', 35], ['Air quality', 20], ['Heat', 0]];

const MOMENTS = [
  ['2:00 PM', 'Rain starts', 'Ravi has been riding since nine. The road floods, and orders stop.', (
    <svg viewBox="0 0 320 180" aria-hidden="true"><path d="M70 92a38 38 0 0 1 74-16 32 32 0 0 1 52 12 28 28 0 0 1 4 54H82a26 26 0 0 1-12-50Z" fill="#dce9f2" />{[92, 122, 152, 182].map((x) => <path key={x} d={`M${x} 150l-8 24`} stroke="#8fc3e8" strokeWidth="6" strokeLinecap="round" />)}</svg>)],
  ['2:05 PM', 'A claim opens by itself', 'The area’s score reaches 95. Everyone covered and on shift there gets a claim. Ravi taps nothing.', (
    <svg viewBox="0 0 320 180" aria-hidden="true"><path d="M80 150a80 80 0 1 1 160 0" fill="none" stroke="#ffffff30" strokeWidth="18" strokeLinecap="round" /><path d="M80 150a80 80 0 0 1 157-24" fill="none" stroke="#ff8a4a" strokeWidth="18" strokeLinecap="round" /><text x="160" y="146" textAnchor="middle" fill="#fff" fontSize="60" fontWeight="700">95</text></svg>)],
  ['4:00 PM', 'The rain ends', 'Two calm readings in a row close the event. Ravi lost 2 hours of a 12-hour shift.', (
    <svg viewBox="0 0 320 180" aria-hidden="true">{Array.from({ length: 12 }, (_, i) => <rect key={i} x={16 + i * 24.5} y="60" width="19" height="64" rx="4" fill={i === 5 || i === 6 ? '#ff8a4a' : '#2fae89'} />)}<text x="16" y="152" fill="#dce9f2" fontSize="17">9 AM</text><text x="304" y="152" textAnchor="end" fill="#dce9f2" fontSize="17">9 PM</text></svg>)],
  ['4:10 PM', 'The amount is worked out', 'He usually earns ₹1,200 a day. Two of twelve hours is a sixth of it: ₹200. A more severe storm pays more.', (
    <svg viewBox="0 0 320 180" aria-hidden="true"><rect x="16" y="66" width="288" height="44" rx="6" fill="#ffffff24" /><rect x="16" y="66" width="48" height="44" rx="6" fill="#16be85" /><text x="16" y="48" fill="#fff" fontSize="26" fontWeight="700">₹200</text><text x="304" y="140" textAnchor="end" fill="#dce9f2" fontSize="19">₹1,200 on a usual day</text></svg>)],
  ['Seconds later', 'The money arrives', 'It goes straight to his UPI ID, and his phone buzzes.', <img src="/story/receipt.jpg" alt="The receipt Ravi gets: ₹200.00 paid to you, 2 of 12 hours lost" loading="lazy" />],
];

const CHECKS = [
  ['Was Ravi covered?', 'His plan has to be running before the rain starts. New cover begins after 24 hours, so nobody can buy it mid-storm.', <svg key="a" viewBox="0 0 300 120" aria-hidden="true"><path d="M20 70H280" stroke="#0f2d4a33" strokeWidth="14" strokeLinecap="round" /><path d="M90 70H280" stroke="#12a372" strokeWidth="14" strokeLinecap="round" /><circle cx="190" cy="70" r="15" fill="#ff7a3d" /><text x="190" y="36" textAnchor="middle" fontSize="18" fill="#0f2d4a">Rain starts</text><text x="90" y="108" textAnchor="middle" fontSize="18" fill="#0f2d4a">Cover starts</text></svg>],
  ['Was he on shift?', 'Only hours he would have worked count. Rain at midnight costs a day rider nothing.', <svg key="b" viewBox="0 0 300 120" aria-hidden="true">{Array.from({ length: 24 }, (_, i) => <rect key={i} x={6 + i * 12} y={i >= 9 && i < 21 ? 24 : 52} width="8" height={i >= 9 && i < 21 ? 64 : 36} rx="3" fill={i === 14 || i === 15 ? '#ff7a3d' : i >= 9 && i < 21 ? '#12a372' : '#0f2d4a33'} />)}<text x="6" y="112" fontSize="17" fill="#0f2d4a">Midnight</text><text x="294" y="112" textAnchor="end" fontSize="17" fill="#0f2d4a">Midnight</text></svg>],
  ['Was he really there?', 'His phone’s location is compared with the area. A fake-location app or many accounts on one phone get a closer look.', <svg key="c" viewBox="0 0 300 120" aria-hidden="true"><circle cx="150" cy="60" r="52" fill="#12a37222" stroke="#12a372" strokeWidth="4" strokeDasharray="9 7" />{[[140, 50], [165, 62], [150, 78], [128, 70]].map(([x, y]) => <circle key={x} cx={x} cy={y} r="7" fill="#12a372" />)}<circle cx="262" cy="32" r="8" fill="#ff7a3d" /><path d="M254 24l16 16m0-16-16 16" stroke="#fff" strokeWidth="3" /></svg>],
  ['Is anything unclear?', 'Then half is paid now, and a person checks the rest. If nobody decides in 48 hours, Ravi gets it anyway.', <svg key="d" viewBox="0 0 300 120" aria-hidden="true"><rect x="16" y="34" width="130" height="52" rx="8" fill="#12a372" /><rect x="154" y="34" width="130" height="52" rx="8" fill="none" stroke="#12a372" strokeWidth="4" strokeDasharray="10 7" /><text x="81" y="67" textAnchor="middle" fontSize="20" fontWeight="700" fill="#fff">Paid now</text><text x="219" y="67" textAnchor="middle" fontSize="20" fontWeight="700" fill="#0f2d4a">In 48 hours</text></svg>],
];

const GATES = [
  ['Approved', 'The claim passes its checks.'],
  ['Written down twice', 'The payment is saved in the database, and a copy is kept on a second one.'],
  ['Picked up', 'A worker process takes the job. If it crashes here, another finishes it.'],
  ['Sent once', 'Every payment has its own number, so the bank ignores a repeat.'],
];

const PLANS = [['Basic', 69, 40], ['Plus', 89, 50], ['Pro', 99, 70]];
const rupees = (n) => `₹${n.toLocaleString('en-IN')}`;

// What the lens finds, by corner of the picture. They sit outside the lens so its edge never cuts the words.
const FINDS = [['Rain and wind', '100 out of 100', 'hot'], ['App outages', '90 out of 100', 'hot'], ['Area', 'Koramangala'], ['On shift, covered', '9 AM to 9 PM']];

function Lens() {
  const box = useRef(null); const touched = useRef(false); const [at, setAt] = useState(50);
  /** Takes the middle of the lens as shares of the picture, and keeps the whole circle inside it. */
  const move = (fx, fy) => {
    const el = box.current; if (!el) return; /* the page can go between two frames */ const w = el.clientWidth; const h = el.clientHeight; const r = Math.min(Math.max(w * 0.18, 105), h * 0.44, w * 0.45);
    const x = clamp(fx * w, r + 6, w - r - 6); const y = clamp(fy * h, r + 6, h - r - 6);
    el.style.setProperty('--x', `${x}px`); el.style.setProperty('--y', `${y}px`); el.style.setProperty('--r', `${r}px`);
    el.querySelectorAll('.st-tag').forEach((t) => {
      const gap = Math.hypot(x - clamp(x, t.offsetLeft, t.offsetLeft + t.offsetWidth), y - clamp(y, t.offsetTop, t.offsetTop + t.offsetHeight));
      t.toggleAttribute('data-on', gap < r);
    });
  };
  useEffect(() => {
    const place = () => move(0.5, 0.5); const watcher = new ResizeObserver(place); watcher.observe(box.current);
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return () => watcher.disconnect();
    // It sweeps by itself until someone takes over, to show that it moves.
    let raf; const sway = (t) => { if (touched.current) return; move(0.5 + Math.sin(t / 1500) * 0.32, 0.5 + Math.cos(t / 1900) * 0.1); raf = requestAnimationFrame(sway); };
    raf = requestAnimationFrame(sway); return () => { watcher.disconnect(); cancelAnimationFrame(raf); };
  }, []);
  const drag = (e) => { touched.current = true; const r = box.current.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width; move(x, (e.clientY - r.top) / r.height); setAt(Math.round(clamp(x) * 100)); };
  return (
    <div className="st-lens-wrap">
      <div ref={box} className="st-lens" onPointerMove={drag} onPointerDown={drag}><Street /><div className="st-lens-seen"><Street seen /></div><span className="st-lens-ring" />
        {FINDS.map(([label, value, hot]) => <div key={label} className="st-tag" data-hot={hot}><span>{label}</span><strong>{value}</strong></div>)}</div>
      <label className="st-slider">Move the lens<input type="range" min="0" max="100" value={at} onChange={(e) => { touched.current = true; setAt(e.target.value); move(e.target.value / 100, 0.5); }} /></label>
    </div>
  );
}

function Cover() {
  const [plan, setPlan] = useState(2); const [name, price, pct] = PLANS[plan];
  return (
    <div className="st-cover">
      <Foil plan={name} name="Ravi Kumar" pct={pct} />
      <div className="st-cover-text">
        <h2>Choose how much to protect</h2>
        <p>Pay once a week by UPI. Move over the card to catch the light.</p>
        <div role="radiogroup" aria-label="Plan" className="st-plans">{PLANS.map(([n, cost, share], i) => (
          <label key={n} className={i === plan ? 'is-on' : ''}><input type="radio" name="plan" checked={i === plan} onChange={() => setPlan(i)} /><span>Shield {n}</span><strong>₹{cost}<small> a week</small></strong>
            <i style={{ width: `${share}%` }} /></label>))}</div>
        <p className="st-cover-sum" aria-live="polite">On a day Ravi would earn ₹1,200, Shield {name} pays up to <strong>{rupees((1200 * pct) / 100)}</strong> for {rupees(price)} a week.</p>
      </div>
    </div>
  );
}

const scrollTo = (top) => window.scrollTo({ top, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });

export default function Story() {
  const root = useRef(null); const canvas = useRef(null); const score = useRef(null); const scene = useRef(null);
  const [now, setNow] = useState(0); const [plain, setPlain] = useState(false);

  useEffect(() => {
    const page = root.current; const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const chapters = [...page.querySelectorAll('[data-chapter]')]; const ride = page.querySelector('.st-ride'); const gates = [...page.querySelectorAll('.st-gate')]; const cards = [...page.querySelectorAll('.st-check')];
    let raf = 0; let alive = true; let seen = -1;
    const smooth = document.documentElement.style.scrollBehavior; document.documentElement.style.scrollBehavior = 'auto';

    // In Ravi's afternoon the weather follows his day, so it clears up as the strip moves on, not as the page does.
    const afternoon = (f, edge) => { const far = ride.scrollWidth - ride.clientWidth; const day = still ? 0.5 : 0.15 + 0.7 * (far > 0 ? clamp(ride.scrollLeft / far) : 0); return f < edge ? Math.max(0, f / edge) * day : f < 1 - edge ? day : Math.min(0.9999, day + ((f - 1 + edge) / edge) * (1 - day)); };
    const update = () => {
      raf = 0; const vh = window.innerHeight; let at = 0;
      chapters.forEach((el, i) => {
        const r = el.getBoundingClientRect(); const p = clamp(-r.top / Math.max(1, r.height - vh)); el.style.setProperty('--p', p.toFixed(4));
        // Within its own chapter the picture follows the scroll; between two chapters it blends over the join.
        if (r.top <= vh * 0.5) at = i + (i === 3 ? afternoon((vh * 0.5 - r.top) / r.height, (vh * 0.5) / r.height) : clamp((vh * 0.5 - r.top) / r.height, 0, 0.9999));
        if (i === 2) { const s = scoreAt(p); if (score.current) score.current.textContent = s; el.style.setProperty('--score', s); el.toggleAttribute('data-on', s >= 65); }
        if (i === 5 && !still) gates.forEach((g, n) => { const z = (clamp(p / 0.9) * (gates.length - 1) - n) * 1000; const far = n === gates.length - 1 ? Math.min(z, 0) : z; g.style.transform = `translate(-50%,-50%) translate3d(0,0,${far}px)`; g.style.opacity = far > 0 ? clamp(1 - far / 330) : clamp(1 + (far + 300) / 480); g.style.visibility = far > 340 ? 'hidden' : 'visible'; });
      });
      cards.forEach((c, i) => { const nextTop = cards[i + 1]?.getBoundingClientRect().top; const under = nextTop === undefined || still ? 0 : clamp(1 - (nextTop - c.getBoundingClientRect().top) / c.offsetHeight); c.style.setProperty('--under', under.toFixed(3)); });
      scene.current?.set(look(at)); page.toggleAttribute('data-day', look(at).day > 0.6); page.toggleAttribute('data-top', window.scrollY < 4);
      if (Math.floor(at) !== seen) { seen = Math.floor(at); setNow(seen); }
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(update); };
    const point = (e) => scene.current?.point(e.clientX, e.clientY);

    Promise.race([document.fonts?.load('800 100px "Anek Latin"', 'Rain₹') ?? Promise.resolve(), new Promise((r) => { setTimeout(r, 2500); })]).catch(() => {}).then(() => {
      if (!alive) return;
      try { scene.current = createScene(canvas.current, { still }); } catch { scene.current = null; }
      setPlain(!scene.current); page.toggleAttribute('data-ready', true); update();
      if (window.__story !== undefined) window.__story = scene.current;
    });
    update(); window.addEventListener('scroll', ask, { passive: true, capture: true }); /* the strip's own scroll too */ window.addEventListener('resize', ask); window.addEventListener('pointermove', point, { passive: true });
    return () => { alive = false; cancelAnimationFrame(raf); document.documentElement.style.scrollBehavior = smooth; window.removeEventListener('scroll', ask, true); window.removeEventListener('resize', ask); window.removeEventListener('pointermove', point); scene.current?.destroy(); scene.current = null; };
  }, []);

  const goTo = (i) => { const el = root.current.querySelectorAll('[data-chapter]')[i]; scrollTo(el.offsetTop + (i && i < CHAPTERS.length - 1 ? Math.min(window.innerHeight * 0.12, 90) : 0)); };
  // While one move is still gliding, the next press counts from where it is heading.
  const heading = useRef({ y: 0, until: 0 });
  const step = useCallback((by) => {
    const from = performance.now() < heading.current.until ? heading.current.y : window.scrollY;
    const y = nextStop(findStops(root.current), from, by); if (y === null) return false;
    const end = document.documentElement.scrollHeight - window.innerHeight; if (by > 0 && from >= end - 4) return false;
    heading.current = { y: Math.min(y, end), until: performance.now() + 700 }; scrollTo(y); return true;
  }, []);

  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches; let last = 0;
    const press = (e) => {
      const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!by || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest?.(e.key === 'ArrowUp' ? 'input' : 'input, .st-board')) return; // the board moves by itself; Up leaves it
      if (still && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) return; // with less motion the page is plain, so these scroll it as usual
      e.preventDefault(); if (e.repeat && e.timeStamp - last < 450) return;
      last = e.timeStamp;
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { const ride = root.current.querySelector('.st-ride'); const r = ride.getBoundingClientRect(); const middle = window.innerHeight / 2; if (r.top <= middle && r.bottom >= middle && rideBy(ride, by)) return; } // sideways through the afternoon first, then on
      if (!step(by) && by > 0) root.current.querySelector('.st-board').focus({ preventScroll: true });
    };
    const letGo = () => { heading.current.until = 0; };
    window.addEventListener('keydown', press); window.addEventListener('wheel', letGo, { passive: true });
    return () => { window.removeEventListener('keydown', press); window.removeEventListener('wheel', letGo); };
  }, [step]);

  return (
    <div ref={root} className="story" data-plain={plain || undefined}>
      <canvas ref={canvas} className="st-canvas" aria-hidden="true" />
      <header className="st-top"><button type="button" className="st-logo" onClick={() => goTo(0)}><Mark />GigKavach</button>
        <nav aria-label="Main"><Link to="/dashboard" className="st-open">Open the app</Link></nav></header>
      <nav className="st-rail" aria-label="Chapters"><button type="button" className="st-arrow" aria-label="Back" onClick={() => step(-1)}><ChevronUp aria-hidden /></button><ol>{CHAPTERS.map((c, i) => <li key={c}><button type="button" aria-label={c} aria-current={i === now ? 'step' : undefined} onClick={() => goTo(i)}><span>{c}</span><i /></button></li>)}</ol><button type="button" className="st-arrow" aria-label="Next" onClick={() => step(1)} disabled={now === CHAPTERS.length - 1}><ChevronDown aria-hidden /></button></nav>

      <main>
        <section data-chapter className="st-hero"><div className="st-stick">
          <h1>Rain stops work. It shouldn’t stop pay.</h1>
          <div className="st-hero-foot"><p>GigKavach watches the weather for delivery riders. When the city stops, it pays them, and nobody fills in a form.</p><button type="button" className="st-button" onClick={() => goTo(1)}>See how it works</button><span className="st-keys">Scroll, or use the arrow keys</span></div>
        </div></section>

        <section data-chapter className="st-see"><div className="st-stick st-pad"><div className="st-head"><h2>The same street, seen two ways</h2><p>Ravi sees rain. GigKavach sees how risky the road is. Move the lens to compare.</p></div><Lens /></div></section>

        <section data-chapter className="st-score"><div className="st-stick st-pad">
          <div className="st-score-text"><h2>At 65, cover starts working</h2><p>Every five minutes, five signals become one score for each area.</p>
            <ul>{SIGNALS.map(([n, v], i) => <li key={n} style={{ '--v': v, '--i': i }}><span>{n}</span><i /></li>)}</ul>
            <p className="st-alert">An official red alert sets the score to 95. Cover is on.</p></div>
          <div className="st-dial"><strong ref={score}>12</strong><span>out of 100</span></div>
        </div></section>

        <section data-chapter className="st-day"><div className="st-stick"><Day moments={MOMENTS} /></div></section>

        <section data-chapter className="st-checks st-pad"><div className="st-head"><h2>Four questions before money moves</h2><p>They take under a second, and Ravi doesn’t have to answer any of them.</p></div>
          {CHECKS.map(([q, a, art], i) => <article key={q} className="st-check" style={{ '--i': i }}><div><h3>{q}</h3><p>{a}</p></div>{art}</article>)}</section>

        <section data-chapter className="st-money"><div className="st-stick"><h2 className="st-money-title">Follow the money</h2><div className="st-space">
          {GATES.map(([t, d]) => <div key={t} className="st-gate"><h3>{t}</h3><p>{d}</p></div>)}
          <div className="st-gate st-phone"><div className="st-phone-top">GigKavach</div><div className="st-message"><img src="/story/receipt.jpg" alt="" loading="lazy" /><strong>₹200.00, paid</strong><span>Sent to: ra•••@upi</span></div><p>Ravi’s phone</p></div>
        </div></div></section>

        <section data-chapter className="st-plan"><div className="st-stick st-pad"><Cover /></div></section>
        <section data-chapter className="st-look"><Board /></section>
      </main>
    </div>
  );
}
