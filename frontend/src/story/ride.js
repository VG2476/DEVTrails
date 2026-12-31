import { clamp } from './timeline';

/** Where the strip rests for each card: the title first, then every moment in the middle of the screen. */
export function restsOf(ride) {
  const far = Math.max(0, ride.scrollWidth - ride.clientWidth); const left = ride.scrollLeft - ride.getBoundingClientRect().left;
  return [...ride.querySelectorAll('article')].map((el) => { const r = el.getBoundingClientRect(); return Math.round(clamp(r.left + left - (ride.clientWidth - r.width) / 2, 0, far)); });
}

let going = { x: 0, until: 0 }; // while it still glides, the next press counts from where it is heading
export function rideTo(ride, x) {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches; going = { x, until: performance.now() + 700 }; ride.scrollTo({ left: x, behavior: still ? 'auto' : 'smooth' });
}
export const letGoRide = () => { going.until = 0; };

/** Moves one card on or back. False when there is none that way, so the page can go on to the next chapter. */
export function rideBy(ride, by) {
  const from = performance.now() < going.until ? going.x : ride.scrollLeft; const rests = [0, ...restsOf(ride)];
  const x = by > 0 ? rests.find((r) => r > from + 8) : rests.findLast((r) => r < from - 8); if (x === undefined) return false; rideTo(ride, x); return true;
}
