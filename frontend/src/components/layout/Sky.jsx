import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { SkyContext } from '../../context/sky';
import { useDark } from '../../hooks/useDark';
import { useData } from '../../hooks/useData';
import { clamp } from '../../story/timeline';
import { paint } from './figures';

const WEATHER = {
  day: { rain: 0, alert: 0, day: 1, split: 0, warm: 0.3 },
  night: { rain: 0.25, alert: 0, day: 0, split: 0.003, warm: 0.15 },
  storm: { rain: 1, alert: 0.65, day: 0, split: 0.03, warm: 0.7 },
};
const NUMBERS = Object.keys(WEATHER.day);
const MORPH = 1100; // milliseconds for the drops to go from one shape to the next
const OVERLAP = 48; // the first panel of each page rises this far over the sky

/**
 * The city from the story, above every page. One canvas stays for the whole visit, so the same drops
 * rearrange from one page's number into the next. It is day or night with the theme, and it storms
 * only while a disruption is really open.
 */
export function Sky({ children }) {
  const frame = useRef(null); const canvas = useRef(null); const engine = useRef(null);
  const [spec, setSpec] = useState(null); const [live, setLive] = useState(false);
  const dark = useDark(); const zones = useData('/zones', { on: ['dci'] });
  const open = useMemo(() => (zones.data || []).filter((z) => z.disrupted), [zones.data]);
  const storm = spec?.storm ?? open.length > 0;
  const weather = storm ? 'storm' : dark ? 'night' : 'day';

  // The scene is loaded after the page, so the numbers and tables never wait for it.
  useEffect(() => {
    let gone = false; let stop = () => {};
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const e = { want: WEATHER.day, now: null, from: 'drift', to: 'drift', next: null, mix: 0, raf: 0, last: 0, scene: null };
    const tick = (t) => {
      e.raf = 0; const dt = Math.min(50, t - (e.last || t)); e.last = t; let busy = false;
      e.now ??= { ...e.want };
      for (const k of NUMBERS) { const gap = e.want[k] - e.now[k]; if (Math.abs(gap) > 0.001) { e.now[k] += still ? gap : gap * Math.min(1, dt / 260); busy = true; } else e.now[k] = e.want[k]; }
      if (e.from !== e.to) { e.mix = still ? 1 : clamp(e.mix + dt / MORPH); busy = true; if (e.mix === 1) { e.from = e.to; e.mix = 0; } }
      if (e.from === e.to && e.next) { e.to = e.next; e.next = null; busy = true; }
      e.scene.set({ ...e.now, from: e.from, to: e.to, mix: e.mix });
      if (busy) e.raf = requestAnimationFrame(tick); else e.last = 0;
    };
    e.wake = () => { if (e.scene && !e.raf) e.raf = requestAnimationFrame(tick); };
    engine.current = e;
    Promise.all([import('../../story/scene'), Promise.race([document.fonts?.load('800 100px "Anek Latin"', '0₹') ?? null, new Promise((r) => { setTimeout(r, 2500); })])]).then(([{ createScene }]) => {
      if (gone) return;
      try { e.scene = createScene(canvas.current, { still, drops: 9000, dot: 2.7 }); } catch { /* the plain sky stays */ }
      if (!e.scene) return;
      const point = (ev) => { const r = canvas.current.getBoundingClientRect(); if (ev.clientY < r.bottom) e.scene.point(ev.clientX - r.left, ev.clientY - r.top); };
      const seen = new IntersectionObserver(([x]) => e.scene.run(x.isIntersecting)); seen.observe(canvas.current);
      let settle; const sized = new ResizeObserver(() => { clearTimeout(settle); settle = setTimeout(() => e.scene.resize(), 90); }); // folding the menu changes the width many times
      sized.observe(canvas.current);
      window.addEventListener('pointermove', point, { passive: true });
      stop = () => { clearTimeout(settle); seen.disconnect(); sized.disconnect(); window.removeEventListener('pointermove', point); e.scene.destroy(); };
      setLive(true); e.wake();
    }).catch(() => {});
    return () => { gone = true; cancelAnimationFrame(e.raf); e.raf = 1; stop(); };
  }, []);

  useEffect(() => { engine.current.want = WEATHER[weather]; engine.current.wake(); }, [weather, live]);

  useEffect(() => {
    const e = engine.current; if (!live || !spec) return;
    const name = spec.shape ? `${spec.page}:${spec.shape}:${spec.value}:${spec.fill}:${spec.data}:${storm}` : storm ? 'rain' : 'drift';
    if (spec.shape) e.scene.define(name, paint(spec, canvas.current, storm));
    if (name === (e.next || e.to)) return;
    e.next = name; e.wake();
  }, [spec, storm, live]);

  // The sky ends just below the page's title, however tall that is.
  const title = spec?.title;
  useEffect(() => {
    if (!title) return undefined;
    const fit = () => { if (!title.isConnected) return; frame.current.style.height = `${Math.round(title.getBoundingClientRect().bottom - frame.current.getBoundingClientRect().top + OVERLAP)}px`; };
    const watch = new ResizeObserver(fit); watch.observe(title); watch.observe(title.parentElement); fit();
    return () => watch.disconnect();
  }, [title]);

  const show = useCallback((next) => setSpec(next), []);
  const value = useMemo(() => ({ show, open }), [show, open]);
  return (
    <SkyContext.Provider value={value}>
      <div ref={frame} className="sky" data-weather={storm ? 'storm' : 'calm'} data-tone={weather === 'day' ? 'day' : 'night'} data-live={live || undefined} aria-hidden="true"><canvas ref={canvas} /></div>
      {children}
    </SkyContext.Provider>
  );
}
