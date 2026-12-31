import { useSyncExternalStore } from 'react';

const KEY = 'gk.cursor'; const listeners = new Set();
// Only for a real mouse or trackpad, and never against what someone has set on their computer.
const QUERIES = [['(hover: hover) and (pointer: fine)', true], ['(prefers-reduced-motion: reduce)', false], ['(forced-colors: active)', false]];
const fits = () => QUERIES.every(([q, want]) => window.matchMedia(q).matches === want);
const wanted = () => localStorage.getItem(KEY) !== 'plain';
const watch = (fn) => { listeners.add(fn); const all = QUERIES.map(([q]) => window.matchMedia(q)); all.forEach((m) => m.addEventListener('change', fn)); return () => { listeners.delete(fn); all.forEach((m) => m.removeEventListener('change', fn)); }; };

export const setPlainCursor = (plain) => { if (plain) localStorage.setItem(KEY, 'plain'); else localStorage.removeItem(KEY); listeners.forEach((fn) => fn()); };
/** fits: this computer can show the custom cursor. on: and it is wanted. */
export const useCursorFits = () => useSyncExternalStore(watch, fits);
export const useCursorOn = () => useSyncExternalStore(watch, () => fits() && wanted());
