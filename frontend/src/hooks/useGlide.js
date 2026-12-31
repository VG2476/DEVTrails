import { useEffect, useRef, useState } from 'react';
import { animate } from 'motion/react';

const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
/** Numbers that glide to their new values instead of jumping. With reduced motion they are simply there. */
export function useGlide(target, first = {}) {
  const [now, setNow] = useState({ ...target, ...first }); const live = useRef(now); const key = JSON.stringify(target);
  useEffect(() => {
    if (calm()) return undefined; const to = JSON.parse(key); const from = live.current;
    const run = animate(0, 1, { duration: 0.65, ease: [0.3, 0.7, 0.2, 1], onUpdate: (t) => { live.current = Object.fromEntries(Object.keys(to).map((k) => [k, t === 1 ? to[k] : from[k] + (to[k] - from[k]) * t])); setNow(live.current); } });
    return () => run.stop();
  }, [key]);
  return calm() ? target : now;
}
