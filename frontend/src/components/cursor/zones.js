// What the cursor becomes over each kind of thing. The first match wins, so the exact thing stands before the surface it lies on.
// A label promises what a click or drag does there, so a place where nothing happens has none.
const ZONES = [
  ['input, textarea, select, option, [contenteditable=true], :disabled, [aria-disabled=true], .st-lens', 'off'], // writing, choosing and switched-off things keep the browser's own cursor
  ['.range-end', 'side'], ['.range-window', 'drag'], ['.money-plot', 'point'],
  ['.matrix button', 'frame', 'Inspect'], [':is(button, a).person, .st-tile', 'drag', 'View'], ['.st-board', 'drag', 'Drag'], ['.st-ride', 'side', 'Drag'],
  ['.side-link', 'nav'], ['a[href], button, summary, [role=button], [role=slider], label[for], .st-plans label', 'wrap'],
  ['.city-canvas', 'aim', 'Explore'], ['.leaflet-container', 'aim', 'Explore'], ['.rings-dial', 'point'],
  ['.pay-row', 'frame'],
];
const FREE = { mode: 'free' };

/** { mode, label, el } for the thing under the pointer. */
export function zoneOf(target) {
  if (!target?.closest) return FREE;
  for (const [match, mode, label] of ZONES) { const el = target.closest(match); if (el) return { mode, label, el }; }
  return FREE;
}
