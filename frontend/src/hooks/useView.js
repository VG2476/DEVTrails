import { useState } from 'react';

/** How someone likes to see a list, remembered on this computer. */
export function useView(page, first) {
  const key = `gk.view.${page}`; const [view, set] = useState(() => localStorage.getItem(key) || first);
  return [view, (next) => { localStorage.setItem(key, next); set(next); }];
}
