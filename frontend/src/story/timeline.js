/** The whole film in one table: at chapter n, this far in, the drops and the sky look like this. */
export const KEYS = [
  { at: 0.00, shape: 'first', rain: 1, alert: 0, day: 0, split: 0.004, warm: 0 },
  { at: 0.46, shape: 'first', rain: 1, alert: 0, day: 0, split: 0.004, warm: 0 },
  { at: 0.62, shape: 'second', rain: 0.8, alert: 0, day: 0, split: 0.004, warm: 0 },
  { at: 0.84, shape: 'second', rain: 0.8, alert: 0, day: 0, split: 0.004, warm: 0 },
  { at: 1.15, shape: 'rain', rain: 0.9, alert: 0, day: 0, split: 0.004, warm: 0 },
  { at: 1.85, shape: 'rain', rain: 1, alert: 0.1, day: 0, split: 0.01, warm: 0 },
  { at: 2.18, shape: 'low', rain: 1, alert: 0.3, day: 0, split: 0.014, warm: 0.3 },
  { at: 2.46, shape: 'low', rain: 1, alert: 0.6, day: 0, split: 0.03, warm: 0.5 },
  { at: 2.56, shape: 'ring', rain: 1, alert: 1, day: 0, split: 0.06, warm: 0.9 },
  { at: 2.63, shape: 'ring', rain: 0.7, alert: 0.8, day: 0, split: 0.004, warm: 1 },
  { at: 2.88, shape: 'ring', rain: 0.7, alert: 0.7, day: 0, split: 0.004, warm: 1 },
  { at: 3.12, shape: 'line', rain: 0.8, alert: 0.4, day: 0, split: 0.004, warm: 0.3 },
  { at: 3.86, shape: 'line', rain: 0.1, alert: 0, day: 0.1, split: 0, warm: 0.2 },
  { at: 4.15, shape: 'drift', rain: 0, alert: 0, day: 0.12, split: 0, warm: 0.2 },
  { at: 4.90, shape: 'drift', rain: 0, alert: 0, day: 0.12, split: 0, warm: 0.2 },
  { at: 5.14, shape: 'rupee', rain: 0, alert: 0, day: 0.15, split: 0, warm: 0.15 },
  { at: 5.34, shape: 'rupee', rain: 0, alert: 0, day: 0.2, split: 0, warm: 0.15 },
  { at: 5.60, shape: 'drift', rain: 0, alert: 0, day: 0.35, split: 0, warm: 0.1 },
  { at: 5.88, shape: 'drift', rain: 0, alert: 0, day: 0.9, split: 0, warm: 0.1 },
  { at: 6.12, shape: 'shield', rain: 0, alert: 0, day: 1, split: 0, warm: 0.4 },
  { at: 6.80, shape: 'shield', rain: 0, alert: 0, day: 1, split: 0, warm: 0.4 },
  { at: 7.05, shape: 'dots', rain: 0, alert: 0, day: 1, split: 0, warm: 0.2 },
];
const NUMBERS = ['rain', 'alert', 'day', 'split', 'warm'];
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));

export function look(at) {
  const i = Math.max(0, KEYS.findLastIndex((k) => k.at <= at)); const a = KEYS[i]; const b = KEYS[i + 1] || a;
  const t = b === a ? 0 : clamp((at - a.at) / (b.at - a.at)); const s = t * t * (3 - 2 * t);
  return { from: a.shape, to: b.shape, mix: a.shape === b.shape ? 0 : t, ...Object.fromEntries(NUMBERS.map((k) => [k, a[k] + (b[k] - a[k]) * s])) };
}

/** The score on screen: it creeps up with the weather, then the red alert sets it to 95. */
export const scoreAt = (p) => Math.round(p < 0.45 ? 12 + (p / 0.45) * 28 : p < 0.6 ? 40 + ((p - 0.45) / 0.15) * 55 : 95);
