/** Where the arrow keys stop: one place on the page for each picture in the story. */
export function findStops(page) {
  const vh = window.innerHeight; const chapters = [...page.querySelectorAll('[data-chapter]')];
  const tops = chapters.map((el, i) => el.offsetTop + (i && i < chapters.length - 1 ? Math.min(vh * 0.12, 90) : 0));
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return tops;
  const [hero, , score, , checks, money] = chapters;
  const within = (el, p) => el.offsetTop + p * (el.offsetHeight - vh);

  // A stuck card reports where it is stuck, so its place is added up from the cards above it.
  let y = checks.offsetTop + parseFloat(getComputedStyle(checks).paddingTop) + checks.querySelector('.st-head').offsetHeight;
  const cards = [...checks.querySelectorAll('.st-check')].map((el) => { const s = getComputedStyle(el); y += parseFloat(s.marginTop); const at = y - parseFloat(s.top); y += el.offsetHeight; return at; });

  const gates = [...money.querySelectorAll('.st-gate')].map((_, n, all) => within(money, (n * 0.9) / (all.length - 1)));
  const all = [...tops, within(hero, 0.88), within(score, 0.3), within(score, 0.8), ...cards, ...gates].sort((a, b) => a - b);
  // Two pictures already on screen together need only one stop.
  return all.filter((at, i) => i === 0 || at - all[i - 1] > vh * 0.12);
}

/** The next stop up or down from here, or null at either end. Browsers round scroll positions, hence the slack. */
export function nextStop(stops, y, step) {
  const found = step > 0 ? stops.find((s) => s > y + 4) : stops.findLast((s) => s < y - 4);
  return found ?? null;
}
