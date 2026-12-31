import { useEffect, useRef } from 'react';
import './board.css';
import { handover } from './handover';

const wrap = (v, size) => ((v % size) + size) % size;

/**
 * A board with no edges: tiles that leave on one side come back on the other. It is drawn four times over,
 * and only the first copy is read out or reached with Tab.
 * drift: moves by itself until touched. upLeaves: the Up arrow is left to the page, and so is a swipe up once the board is back where it began.
 */
export function DragBoard({ items, id, columns, step, label, drift = false, upLeaves = false, children }) {
  const view = useRef(null); const tiles = useRef([]); const at = useRef({ x: 40, y: 30, vx: drift ? -0.25 : 0, vy: drift ? -0.12 : 0, held: null, moved: 0 });
  const count = items.length;

  useEffect(() => {
    const box = view.current; const s = at.current; const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches; let raf = 0; let visible = false;
    const world = { x: columns * step.x, y: Math.ceil(count / columns) * step.y };
    const spot = (i) => { const n = i % count; const copy = Math.floor(i / count);
      return [wrap((n % columns) * step.x + (copy % 2) * world.x + s.x + step.x, world.x * 2) - step.x, wrap(Math.floor(n / columns) * step.y + Math.floor(copy / 2) * world.y + ((n % columns) % 2) * 26 + s.y + step.y, world.y * 2) - step.y]; };
    const place = () => tiles.current.slice(0, count * 4).forEach((el, i) => {
      if (!el) return;
      const [x, y] = spot(i); el.style.transform = `translate3d(${x}px,${y}px,0)`;
      el.style.visibility = i >= count && (x > box.clientWidth || y > box.clientHeight) ? 'hidden' : 'visible'; // the first copy stays reachable with Tab
    });
    const moving = () => Math.hypot(s.vx, s.vy) > 0.05;
    const tick = () => {
      raf = 0;
      if (!s.held && !box.matches(':focus-within')) { s.x += s.vx; s.y += s.vy; const slow = drift && Math.hypot(s.vx, s.vy) <= 0.3 ? 1 : 0.95; s.vx *= slow; s.vy *= slow; place(); }
      wake();
    };
    const wake = () => { if (visible && !still && !raf && (drift || s.held || moving())) raf = requestAnimationFrame(tick); };
    const watcher = new IntersectionObserver(([e]) => { visible = e.isIntersecting; wake(); }); watcher.observe(box);
    const down = (e) => { if (e.button) return; s.held = { x: e.clientX, y: e.clientY }; s.moved = 0; s.vx = 0; s.vy = 0; };
    const move = (e) => {
      if (!s.held) return;
      const dx = e.clientX - s.held.x; const dy = e.clientY - s.held.y; s.moved += Math.abs(dx) + Math.abs(dy);
      if (s.moved > 6 && !box.hasPointerCapture(e.pointerId)) { box.setPointerCapture(e.pointerId); box.dataset.held = ''; }
      s.x += dx; s.vx = dx; s.held = { x: e.clientX, y: e.clientY };
      if (e.pointerType !== 'touch') { s.y += dy; s.vy = dy; } // on a phone, up and down still scrolls the page
      place();
    };
    const up = () => { s.held = null; delete box.dataset.held; if (still) { s.vx = 0; s.vy = 0; } wake(); };
    // A trackpad swipe moves the board. The one who has the start of a swipe keeps all of it, so a scroll that began on the page isn't caught by a board on its way.
    let mine = false; let fresh = true; let last = 0; let gone = 0; const hand = handover();
    const start = (e) => { fresh = e.timeStamp - last > 150; last = e.timeStamp; if (!box.contains(e.target)) mine = false; };
    const wheel = (e) => {
      if (e.ctrlKey) return; // a pinch
      const unit = e.deltaMode ? 16 : 1; const dx = e.deltaX * unit; let dy = e.deltaY * unit;
      if (fresh) { const page = document.documentElement; const end = window.scrollY + window.innerHeight >= page.scrollHeight - 2; mine = !upLeaves || Math.abs(dx) > Math.abs(dy) || (dy > 0 ? end : gone > 0); }
      if (!mine) { hand.pass(e); return; } hand.use(e); if (upLeaves) { dy = Math.max(dy, -gone); gone += dy; } // back where it began, the next swipe up leaves
      s.x -= dx; s.y -= dy; if (!drift) { s.vx = 0; s.vy = 0; } place();
    };
    const click = (e) => { if (s.moved > 6 && e.detail) { e.preventDefault(); e.stopPropagation(); } };
    const keys = (e) => { const by = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowDown: [0, -60], ...(!upLeaves && { ArrowUp: [0, 60] }) }[e.key]; if (by && e.target === box) { e.preventDefault(); s.x += by[0]; s.y += by[1]; place(); } };
    // Tab brings a tile that is out of sight into view; a press leaves the board where it is.
    const focus = (e) => { const i = tiles.current.findIndex((el) => el?.contains(e.target)); if (i < 0 || s.held) return; const [x, y] = spot(i); if (x < 0 || y < 0 || x + step.x > box.clientWidth || y + step.y > box.clientHeight) { s.x += 24 - x; s.y += 24 - y; } box.scrollTo(0, 0); place(); };
    box.addEventListener('pointerdown', down); box.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up); window.addEventListener('wheel', start, { passive: true, capture: true }); box.addEventListener('wheel', wheel, { passive: false }); box.addEventListener('click', click, true); box.addEventListener('keydown', keys); box.addEventListener('focusin', focus); window.addEventListener('resize', place);
    place();
    return () => { cancelAnimationFrame(raf); visible = false; watcher.disconnect(); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); window.removeEventListener('resize', place); box.removeEventListener('pointerdown', down); box.removeEventListener('pointermove', move); window.removeEventListener('wheel', start, true); box.removeEventListener('wheel', wheel); box.removeEventListener('click', click, true); box.removeEventListener('keydown', keys); box.removeEventListener('focusin', focus); };
  }, [count, columns, step.x, step.y, drift, upLeaves]);

  return (
    <div ref={view} className="st-board" role="group" tabIndex={0} aria-label={label}>
      {[0, 1, 2, 3].map((copy) => items.map((item, i) => (
        <div key={`${copy}${id(item)}`} ref={(el) => { tiles.current[copy * count + i] = el; }} className="st-spot" aria-hidden={copy ? true : undefined}>{children(item, copy > 0)}</div>)))}
    </div>
  );
}
