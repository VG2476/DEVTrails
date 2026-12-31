import { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Button } from '../common/ui';
import { STEPS } from './steps';
import './tour.css';

const GAP = 14; const EDGE = 12;
/** Beside the lit part where there is room, otherwise over its lower edge. On a phone the card stays at the bottom. */
function place(card, r) {
  const { innerWidth: w, innerHeight: h } = window; const c = card.getBoundingClientRect(); const fit = (v, size, room) => Math.max(EDGE, Math.min(v, room - size - EDGE));
  if (w < 640) return [EDGE, h - c.height - EDGE];
  if (!r) return [(w - c.width) / 2, (h - c.height) / 2];
  const middle = fit(r.left + r.width / 2 - c.width / 2, c.width, w);
  if (r.bottom + GAP + c.height + EDGE < h) return [middle, r.bottom + GAP];
  if (r.top - GAP - c.height > EDGE) return [middle, r.top - GAP - c.height];
  if (r.right + GAP + c.width + EDGE < w) return [r.right + GAP, fit(r.top, c.height, h)];
  if (r.left - GAP - c.width > EDGE) return [r.left - GAP - c.width, fit(r.top, c.height, h)];
  return [fit(r.right - c.width - GAP, c.width, w), fit(r.bottom - c.height - GAP, c.height, h)];
}

/** Walks through the pages, lighting up one part at a time. Pages load at their own speed, so the light follows the part on every frame. */
export default function Tour({ onEnd }) {
  const [at, setAt] = useState(0); const card = useRef(null); const light = useRef(null); const next = useRef(null);
  const go = useNavigate(); const { pathname } = useLocation(); const here = useRef(pathname);
  const step = STEPS[at]; const last = at === STEPS.length - 1;
  useEffect(() => { here.current = pathname; }, [pathname]);
  useEffect(() => { if (step.page && here.current !== step.page) go(step.page); next.current?.focus({ preventScroll: true }); }, [step, go]);

  useEffect(() => {
    let frame; let found = null;
    const follow = () => {
      const ready = !step.page || here.current === step.page; const part = ready && step.part ? document.querySelector(step.part) : null;
      if (part && getComputedStyle(part).position !== 'fixed' && !part.closest('.app-top')) {
        // Scrolls to the part, and again whenever the page around it grows. The person's own scrolling changes neither number.
        const { top, height } = part.getBoundingClientRect(); const y = top + window.scrollY; const where = `${Math.round(y)} ${Math.round(height)} ${document.documentElement.scrollHeight}`;
        if (where !== found) { found = where; window.scrollTo(0, Math.max(0, y - (window.innerWidth < 640 ? 84 : Math.max(84, (window.innerHeight - height) / 2.6)))); }
      }
      const r = part?.getBoundingClientRect(); const lit = r?.width ? r : null;
      if (light.current && card.current) {
        light.current.dataset.lit = Boolean(lit);
        light.current.style.cssText = lit ? `left:${lit.left - 6}px;top:${lit.top - 6}px;width:${lit.width + 12}px;height:${lit.height + 12}px` : '';
        const [x, y] = place(card.current, lit); card.current.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
      }
      frame = requestAnimationFrame(follow);
    };
    follow(); return () => cancelAnimationFrame(frame);
  }, [step]);

  const move = (by) => { if (at + by >= STEPS.length) onEnd(); else setAt(Math.max(0, at + by)); };
  useEffect(() => {
    const key = (e) => {
      const act = { Escape: onEnd, ArrowRight: () => !last && move(1), ArrowLeft: () => move(-1) }[e.key];
      if (act) { e.preventDefault(); e.stopPropagation(); act(); return; }
      if (e.key === 'Tab') { // stays inside the card: the page behind it is covered
        const stops = [...card.current.querySelectorAll('button:not(:disabled)')]; const i = stops.indexOf(document.activeElement); e.preventDefault();
        stops[(i + (e.shiftKey ? -1 : 1) + stops.length) % stops.length]?.focus();
      }
    };
    document.addEventListener('keydown', key, true); return () => document.removeEventListener('keydown', key, true);
  });
  return (
    <div className="tour">
      <div ref={light} className="tour-light" data-lit="false" />
      <section ref={card} className="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-text">
        <button type="button" className="tour-close" onClick={onEnd} aria-label="Close the tour"><X aria-hidden /></button>
        <div aria-live="polite"><h2 id="tour-title">{step.title}</h2><p id="tour-text">{step.text}</p></div>
        <div className="tour-foot"><progress max={STEPS.length} value={at + 1} aria-hidden="true" /><span>{at + 1} of {STEPS.length}</span>
          {at > 0 && <Button small variant="outline" onClick={() => move(-1)}>Back</Button>}
          <button ref={next} type="button" className="tour-next" onClick={() => move(1)}>{last ? 'Finish' : 'Next'}</button></div>
      </section>
    </div>
  );
}
