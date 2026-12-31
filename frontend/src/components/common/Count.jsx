import { useEffect, useRef } from 'react';
import { animate } from 'motion/react';

const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** A number that runs from the last value to the new one, so a change is noticed. It always ends on the exact value. */
export function Count({ value, format, className }) {
  const el = useRef(null); const last = useRef(0); const say = useRef(format);
  useEffect(() => { say.current = format; });
  useEffect(() => {
    const from = last.current; const box = el.current; last.current = value; const write = (v) => { box.textContent = say.current(v); };
    if (value == null || from === value || calm()) { write(value); return undefined; }
    const run = animate(from ?? 0, value, { duration: 0.8, ease: [0.2, 0.7, 0.2, 1], onUpdate: write, onComplete: () => write(value) });
    return () => { run.stop(); write(value); };
  }, [value]);
  return <span ref={el} className={className}>{format(value)}</span>;
}
