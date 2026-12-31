import { useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { handover } from '../components/common/handover';
import { letGoRide, restsOf, rideBy, rideTo } from './ride';

/** Ravi's afternoon as a strip that moves sideways: by a swipe, by dragging, with the arrows, or by picking a time. Up and down belong to the page. */
export function Day({ moments }) {
  const ride = useRef(null); const [at, setAt] = useState({ card: 0, start: true, end: false });
  useEffect(() => {
    const el = ride.current; let held = null; let moved = 0; let side = false; let last = 0; const hand = handover();
    const look = () => { const x = el.scrollLeft; const far = el.scrollWidth - el.clientWidth; const rests = restsOf(el);
      const card = x >= far - 2 ? rests.length - 1 : rests.reduce((best, r, i) => (Math.abs(r - x) < Math.abs(rests[best] - x) ? i : best), 0);
      setAt((was) => { const now = { card, start: x < 2, end: x >= far - 2 }; return was.card === now.card && was.start === now.start && was.end === now.end ? was : now; }); // the line of times fills from card to card
      el.parentElement.style.setProperty('--ride', card / (rests.length - 1)); };
    const down = (e) => { if (e.button || getComputedStyle(el).overflowX !== 'hidden') return; held = e.clientX; moved = 0; letGoRide(); }; // on a phone the browser scrolls it
    const move = (e) => { if (held === null) return; const by = e.clientX - held; held = e.clientX; moved += Math.abs(by); if (moved > 6 && !el.hasPointerCapture(e.pointerId)) { el.setPointerCapture(e.pointerId); el.dataset.held = ''; } el.scrollLeft -= by; };
    // Browsers give a swipe down that is a little slanted to the strip, and the page stands still. So only a sideways swipe moves the strip.
    const wheel = (e) => {
      if (e.ctrlKey) return; const [dx, dy] = [Math.abs(e.deltaX), Math.abs(e.deltaY)]; const fresh = e.timeStamp - last > 150; last = e.timeStamp;
      if (fresh || dx > dy * 3 || dy > dx * 3) side = dx > dy; if (!side) { hand.pass(e); return; } hand.use(e); letGoRide(); el.scrollLeft += e.deltaX * (e.deltaMode ? 16 : 1);
    };
    const up = () => { held = null; delete el.dataset.held; };
    el.addEventListener('scroll', look, { passive: true }); el.addEventListener('wheel', wheel, { passive: false }); el.addEventListener('pointerdown', down); el.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
    const watch = new ResizeObserver(look); watch.observe(el);
    return () => { watch.disconnect(); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); el.removeEventListener('scroll', look); el.removeEventListener('wheel', wheel); el.removeEventListener('pointerdown', down); el.removeEventListener('pointermove', move); };
  }, []);
  return (
    <>
      <div ref={ride} className="st-ride" role="group" tabIndex={0} aria-label="One afternoon for Ravi. Left and right move through his day">
        <div className="st-track"><div className="st-day-title"><h2>One afternoon for Ravi</h2><p>An example. Swipe or drag sideways to move through his day.</p></div>
          {moments.map(([time, title, text, art], i) => <article key={time} data-now={i === at.card || undefined}><time>{time}</time><div className="st-art">{art}</div><h3>{title}</h3><p>{text}</p></article>)}</div>
      </div>
      <div className="st-times" role="group" aria-label="Moments of the afternoon">
        <button type="button" className="st-turn" aria-label="Earlier" disabled={at.start} onClick={() => rideBy(ride.current, -1)}><ChevronLeft aria-hidden /></button>
        <ol>{moments.map(([time], i) => <li key={time}><button type="button" aria-current={i === at.card ? 'step' : undefined} onClick={() => rideTo(ride.current, restsOf(ride.current)[i])}><i />{time}</button></li>)}</ol>
        <button type="button" className="st-turn" aria-label="Later" disabled={at.end} onClick={() => rideBy(ride.current, 1)}><ChevronRight aria-hidden /></button>
      </div>
    </>
  );
}
