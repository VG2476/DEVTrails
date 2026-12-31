import { lazy } from 'react';

const files = {
  Dashboard: () => import('./Dashboard'),
  Heatmap: () => import('./Heatmap'),
  Workers: () => import('./Workers'),
  Payouts: () => import('./Payouts'),
  Analytics: () => import('./Analytics'),
  Fraud: () => import('./Fraud'),
  Demo: () => import('./Demo'),
  Simulator: () => import('./Simulator'),
  System: () => import('./System'),
  Settings: () => import('./Settings'),
};

/** The pages behind the sign-in. Each has its own file, so the first page opens fast. */
export const pages = Object.fromEntries(Object.entries(files).map(([name, load]) => [name, lazy(load)]));

/** Fetches the other pages quietly, one at a time, so a connection that hangs later can't leave an empty page. */
export async function fetchAhead() {
  for (const load of Object.values(files)) await load().catch(() => {}); // a page that fails here is tried again when it is opened
}
