import { useSyncExternalStore } from 'react';

const root = document.documentElement;
const listeners = new Set();
const saved = localStorage.getItem('darkMode');
// The operations app opens dark until someone chooses otherwise. A rider's own page follows their phone.
const forRiders = /^\/(worker|link)(\/|$)/.test(window.location.pathname);
root.classList.toggle('dark', saved === null ? !forRiders || (window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false) : saved === 'true');

export const setDark = (on) => { root.classList.toggle('dark', on); localStorage.setItem('darkMode', String(on)); listeners.forEach((fn) => fn()); };
export const useDark = () => useSyncExternalStore((fn) => { listeners.add(fn); return () => listeners.delete(fn); }, () => root.classList.contains('dark'));
