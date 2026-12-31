import { useMemo, useSyncExternalStore } from 'react';
import { isReadOnly, onChange } from '../api/client';

/** The saved login, kept in step across components and browser tabs. */
export function useSession(client) {
  const raw = useSyncExternalStore((fn) => { const stop = onChange(fn); window.addEventListener('storage', fn); return () => { stop(); window.removeEventListener('storage', fn); }; }, () => localStorage.getItem(client.key));
  return useMemo(() => (raw ? JSON.parse(raw) : null), [raw]);
}
export const useReadOnly = () => useSyncExternalStore(onChange, isReadOnly);
