import { useCallback, useEffect, useLayoutEffect, useRef } from 'react';
import { animate, motionValue } from 'motion/react';

const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const FAST = { type: 'spring', stiffness: 620, damping: 46 }; const SLOW = { type: 'spring', stiffness: 400, damping: 38 };

/** The mark behind the open page. The edge in front moves first and the one behind follows, so it stretches like a drop. */
export function useLiquid(nav, drop, path) {
  const edges = useRef(null);
  useLayoutEffect(() => {
    const link = nav.current?.querySelector('[aria-current="page"]'); const el = drop.current; el.hidden = !link; if (!link) return undefined;
    const from = link.offsetTop; const to = from + link.offsetHeight; const first = !edges.current; edges.current ??= [motionValue(from), motionValue(to)]; const [a, b] = edges.current;
    const draw = () => { const long = Math.max(8, b.get() - a.get()); el.style.height = `${long}px`; el.style.transform = `translateY(${a.get()}px) scaleX(${1 - Math.min(0.08, Math.max(0, long - (to - from)) / 1500)})`; };
    if (first || calm()) { a.jump(from); b.jump(to); draw(); return undefined; }
    const down = from > a.get(); const stops = [a.on('change', draw), b.on('change', draw)]; const runs = [animate(a, from, down ? SLOW : FAST), animate(b, to, down ? FAST : SLOW)];
    return () => { runs.forEach((r) => r.stop()); stops.forEach((stop) => stop()); };
  }, [nav, drop, path]);
}

/** Icons near the pointer grow while the menu is folded, and a soft light follows the pointer while it is open. Both are CSS; this only says where the pointer is. */
export function useMagnet() {
  const frame = useRef(0); useEffect(() => () => cancelAnimationFrame(frame.current), []);
  const move = useCallback((e) => {
    if (e.pointerType !== 'mouse') return; const box = e.currentTarget; const { clientX: x, clientY: y } = e; cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const all = [...box.querySelectorAll('.side-link')].map((el) => [el, el.getBoundingClientRect()]); const still = calm(); // read everything first, then write
      for (const [el, r] of all) { const off = y - r.top - r.height / 2; const near = still ? 0 : Math.exp(-((off / 46) ** 2)); el.style.setProperty('--near', near.toFixed(3)); el.style.setProperty('--pull', `${(Math.max(-12, Math.min(12, off)) * near * 0.28).toFixed(1)}px`); el.style.setProperty('--px', `${Math.round(x - r.left)}px`); el.style.setProperty('--py', `${Math.round(y - r.top)}px`); }
    });
  }, []);
  const leave = useCallback((e) => { cancelAnimationFrame(frame.current); e.currentTarget.querySelectorAll('.side-link').forEach((el) => { el.style.setProperty('--near', 0); el.style.setProperty('--pull', '0px'); }); }, []);
  return { onPointerMove: move, onPointerLeave: leave };
}
