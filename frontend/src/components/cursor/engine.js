import { zoneOf } from './zones';

const SIZE = { free: 34, nav: 26, point: 26, aim: 56, drag: 66, side: 46, off: 20 };
const FRAMED = { frame: 4, wrap: 4 }; // these take the shape of the thing itself, with this much room around it
const root = document.documentElement;

/** A spring for several numbers at once. It passes its goal a little and comes back. */
function spring(values, stiffness, damping) {
  const now = { ...values }; const speed = Object.fromEntries(Object.keys(values).map((k) => [k, 0]));
  return { now, speed, jump: (to) => Object.keys(to).forEach((k) => { now[k] = to[k]; speed[k] = 0; }),
    step(to, dt) { let moving = false; for (const k of Object.keys(to)) { speed[k] += ((to[k] - now[k]) * stiffness - speed[k] * damping) * dt; now[k] += speed[k] * dt; if (Math.abs(to[k] - now[k]) > 0.1 || Math.abs(speed[k]) > 4) moving = true; else { now[k] = to[k]; speed[k] = 0; } } return moving; } };
}

/** True when the pointer is on the letters themselves, not on the empty space beside them. */
function onWords(el, x, y) {
  if (!el?.childNodes || getComputedStyle(el).userSelect === 'none') return false; const range = document.createRange();
  return [...el.childNodes].some((n) => { if (n.nodeType !== 3 || !n.data.trim()) return false; range.selectNodeContents(n); return [...range.getClientRects()].some((r) => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom); });
}

/**
 * Draws the halo around the pointer. The pointer itself is a CSS cursor, moved by the computer, so a click always lands where it points.
 * Frames are asked for only while something moves. Returns a function that puts everything back.
 */
export function startCursor(el) {
  if (!el.animate || !el.getAnimations) return () => {}; // an older browser keeps its normal cursor
  const halo = el.querySelector('.cur-halo'); const tag = el.querySelector('.cur-tag'); const ripple = el.querySelector('.cur-ripple');
  const place = spring({ x: 0, y: 0 }, 420, 30); const shape = spring({ w: 34, h: 34, r: 17 }, 380, 27); const pull = spring({ x: 0, y: 0 }, 320, 22);
  let raf = 0; let last = 0; let seen = false; let held = false; let words = null; let lit = null; let magnet = null; let zone = { mode: 'free' }; let asked = zone; const at = { x: 0, y: 0, target: null };

  const letGo = () => { // the button glides back by itself
    if (!magnet) return; for (const part of magnet.parts) { const from = part.style.translate; part.style.translate = ''; if (from) part.animate([{ translate: from }, { translate: '0 0' }], { duration: 260, easing: 'cubic-bezier(.2, 1.5, .4, 1)' }); }
    magnet = null; pull.jump({ x: 0, y: 0 });
  };
  const enter = (next) => {
    if (next.el === asked.el && next.mode === asked.mode && next.label === asked.label) return; letGo(); asked = next; zone = { ...next }; const big = next.el?.getBoundingClientRect();
    if (next.mode === 'wrap' && (big.width > 280 || big.height > 76)) zone = { ...next, mode: 'free' }; // too big to hold: the halo stays round
    if (zone.mode === 'wrap' || zone.mode === 'nav') magnet = { el: next.el, parts: zone.mode === 'nav' ? [...next.el.children].filter((c) => !c.matches('.side-count')) : [next.el] };
    if (zone.mode === 'frame' || zone.mode === 'wrap') zone.round = parseFloat(getComputedStyle(next.el).borderTopLeftRadius) || 8;
    halo.dataset.mode = zone.mode; if (next.label) tag.textContent = next.label; tag.getAnimations().forEach((a) => a.cancel());
    if (next.label) tag.animate([{ opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, offset: 0.1 }, { opacity: 1, scale: 1, offset: 0.88 }, { opacity: 0, scale: 1 }], { duration: 1900, easing: 'ease-out' }); // said once, then out of the way
  };
  const read = () => {
    enter(zoneOf(at.target)); const text = zone.mode === 'free' && onWords(at.target, at.x, at.y) ? at.target : null;
    if (text !== words) { words?.removeAttribute('data-cur-text'); text?.setAttribute('data-cur-text', ''); words = text; }
    const card = at.target?.closest?.('.person, .st-tile'); if (card !== lit) { lit?.style.removeProperty('--cur-lit'); lit = card; halo.toggleAttribute('data-light', Boolean(card)); }
    if (lit) { const r = lit.getBoundingClientRect(); lit.style.setProperty('--gx', `${Math.round(at.x - r.left)}px`); lit.style.setProperty('--gy', `${Math.round(at.y - r.top)}px`); lit.style.setProperty('--cur-lit', 1); }
  };
  const draw = (time) => {
    const dt = Math.max(0.004, Math.min(0.032, (time - last) / 1000)); // the first frame can be stamped a little before the event that asked for it
    last = time; if (at.fresh) { at.fresh = false; read(); }
    let goal = { x: at.x, y: at.y }; let size = SIZE[zone.mode] ?? 34; let form = { w: size, h: size, r: size / 2 }; let busy = false;
    if (magnet?.el.isConnected) { // up to a few pixels towards the pointer, so the pointer never slips off
      const r = magnet.el.getBoundingClientRect(); const own = zone.mode === 'wrap' ? pull.now : { x: 0, y: 0 }; const reach = (v, half) => Math.max(-1, Math.min(1, v / half));
      busy = pull.step({ x: reach(at.x - (r.left - own.x + r.width / 2), r.width / 2) * 4, y: reach(at.y - (r.top - own.y + r.height / 2), r.height / 2) * 3 }, dt); for (const part of magnet.parts) part.style.translate = `${pull.now.x.toFixed(2)}px ${pull.now.y.toFixed(2)}px`;
    }
    if (zone.mode in FRAMED && zone.el.isConnected) { const r = zone.el.getBoundingClientRect(); const room = FRAMED[zone.mode] * 2; const left = Math.max(2, r.left); const right = Math.min(window.innerWidth - 2, r.right); goal = { x: (left + right) / 2, y: r.top + r.height / 2 }; form = { w: right - left + room, h: r.height + room, r: zone.round + room / 2 }; }
    if (held) form = { w: form.w * (zone.mode in FRAMED ? 1 : 0.82), h: form.h * (zone.mode in FRAMED ? 1 : 0.82), r: form.r };
    for (let left = dt; left > 0; left -= 0.008) { const t = Math.min(0.008, left); const a = place.step(goal, t); const b = shape.step(form, t); busy = busy || a || b; } // small steps keep the springs steady on a slow screen
    const { x, y } = place.now; const { w, h, r } = shape.now; const fast = Math.hypot(place.speed.x, place.speed.y); const pullOut = zone.mode === 'free' ? Math.min(0.38, fast / 3800) : 0;
    halo.style.width = `${w.toFixed(1)}px`; halo.style.height = `${h.toFixed(1)}px`; halo.style.borderRadius = `${r.toFixed(1)}px`;
    halo.style.transform = `translate3d(${(x - w / 2).toFixed(1)}px, ${(y - h / 2).toFixed(1)}px, 0)${pullOut > 0.01 ? ` rotate(${Math.atan2(place.speed.y, place.speed.x).toFixed(3)}rad) scale(${(1 + pullOut).toFixed(3)}, ${(1 - pullOut * 0.6).toFixed(3)})` : ''}`;
    const flip = at.x > window.innerWidth - 90; tag.style.transform = `translate3d(${at.x + (flip ? -14 : 16)}px, ${at.y + (at.y > window.innerHeight - 60 ? -40 : 20)}px, 0)${flip ? ' translateX(-100%)' : ''}`;
    raf = busy ? requestAnimationFrame(frame) : 0;
  };
  const frame = (time) => { try { draw(time); } catch (error) { console.error(error); stop(); } }; // whatever goes wrong here, the normal cursor comes back
  const wake = () => { if (!raf && seen) { last = performance.now(); raf = requestAnimationFrame(frame); } };
  const hide = () => { if (!seen) return; seen = false; cancelAnimationFrame(raf); raf = 0; el.classList.remove('is-on'); root.classList.remove('gk-cursor'); letGo(); words?.removeAttribute('data-cur-text'); words = null; lit?.style.removeProperty('--cur-lit'); lit = null; zone = { mode: 'free' }; asked = zone; };
  const move = (e) => {
    if (e.pointerType !== 'mouse') { hide(); return; } at.x = e.clientX; at.y = e.clientY; at.target = e.target; at.fresh = true;
    if (!seen) { seen = true; place.jump({ x: at.x, y: at.y }); root.classList.add('gk-cursor'); el.classList.add('is-on'); } wake();
  };
  const down = (e) => { if (e.pointerType !== 'mouse') { hide(); return; } held = true; if (zone.mode !== 'off') { ripple.style.left = `${e.clientX}px`; ripple.style.top = `${e.clientY}px`; ripple.animate([{ opacity: 0.75, transform: 'translate(-50%, -50%) scale(.25)' }, { opacity: 0, transform: 'translate(-50%, -50%) scale(1)' }], { duration: 420, easing: 'ease-out' }); } halo.dataset.held = ''; wake(); };
  const up = () => { held = false; delete halo.dataset.held; wake(); };
  const out = (e) => { if (!e.relatedTarget) hide(); };
  const scroll = () => { if (zone.mode in FRAMED) wake(); };
  const keys = (e) => { if (e.key === 'Tab') el.classList.remove('is-on'); }; const back = () => { if (seen) el.classList.add('is-on'); }; // by keyboard, the focus ring is the pointer
  // A panel opened in full lies above everything, so the halo has to be put on top again.
  const above = (e) => { if (e.target !== el && e.newState === 'open' && e.target.popover) { el.hidePopover?.(); el.showPopover?.(); } };
  const on = [[window, 'pointermove', move], [window, 'pointermove', back], [window, 'pointerover', move], [window, 'pointerdown', down], [window, 'pointerup', up], [window, 'pointercancel', up], [document, 'pointerout', out], [window, 'blur', hide], [window, 'scroll', scroll], [window, 'keydown', keys], [document, 'toggle', above]];
  on.forEach(([on_, type, fn]) => on_.addEventListener(type, fn, { passive: true, capture: true })); el.showPopover?.();
  function stop() { hide(); on.forEach(([on_, type, fn]) => on_.removeEventListener(type, fn, { capture: true })); }
  return stop;
}
