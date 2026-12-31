import { useEffect, useRef } from 'react';
import { createScene } from './scene';

const STORM = { from: 'rain', to: 'shield', mix: 0, rain: 0.8, alert: 0, day: 0, split: 0.004, warm: 0.12 };
const MOODS = {
  storm: { mix: 1 }, // the rain gathers into a shield
  wrong: { mix: 0.72, alert: 0.9, split: 0.05, warm: 0.9 }, // it cracks for a moment
  clear: { mix: 1, rain: 0, day: 1, split: 0, warm: 0.4 }, // signed in: the storm passes
};
const NUMBERS = ['mix', 'rain', 'alert', 'day', 'split', 'warm'];

/** The city from the story behind the sign-in page. It answers what happens there through its mood. */
export default function Window({ mood = 'storm' }) {
  const canvas = useRef(null); const want = useRef(STORM);
  useEffect(() => { want.current = { ...STORM, ...MOODS[mood] }; }, [mood]);
  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches; let scene = null; let raf = 0; const now = { ...STORM };
    const tick = () => {
      let moved = false;
      for (const k of NUMBERS) { const gap = want.current[k] - now[k]; if (Math.abs(gap) > 0.0005) { now[k] += still ? gap : gap * (k === 'mix' ? 0.035 : 0.07); moved = true; } }
      if (moved) scene.set(now);
      raf = requestAnimationFrame(tick);
    };
    try { scene = createScene(canvas.current, { still }); } catch { /* the plain background stays */ }
    if (scene) { scene.set(now); tick(); }
    const point = (e) => scene?.point(e.clientX, e.clientY);
    window.addEventListener('pointermove', point, { passive: true });
    return () => { cancelAnimationFrame(raf); window.removeEventListener('pointermove', point); scene?.destroy(); };
  }, []);
  return <canvas ref={canvas} aria-hidden="true" className="lg-canvas" />;
}
