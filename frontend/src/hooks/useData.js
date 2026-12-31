import { useCallback, useEffect, useRef, useState } from 'react';
import { staff } from '../api/client';
import { useLive } from '../context/live';

/**
 * Loads one API path and keeps it fresh: when a matching live event arrives, or on a timer.
 * Earlier data stays on screen while it reloads, or if a reload fails.
 */
export function useData(path, { on = [], client = staff, every } = {}) {
  const { status, subscribe } = useLive();
  const [state, setState] = useState({ path: null, data: null, error: null });
  const latest = useRef(0);
  const kinds = on.join();

  const reload = useCallback(async () => {
    if (!path) return;
    const call = ++latest.current;
    try {
      const data = await client.get(path);
      if (call === latest.current) setState({ path, data, error: null });
    } catch (error) {
      if (call === latest.current) setState((s) => ({ path, data: s.path === path ? s.data : null, error }));
    }
  }, [path, client]);

   
  useEffect(() => { reload(); return () => { latest.current += 1; }; }, [reload]);

  useEffect(() => {
    if (!path || (status === 'recorded' && !every)) return undefined;
    const timer = setInterval(() => { if (!document.hidden) reload(); }, every ?? (status === 'live' && kinds ? 60000 : 15000));
    return () => clearInterval(timer);
  }, [path, status, reload, every, kinds]);

  useEffect(() => {
    if (!kinds) return undefined;
    let timer;
    const wanted = new Set([...kinds.split(','), 'reset']);
    // Many events can arrive together in a storm; answer them with one reload.
    const stop = subscribe((event) => { if (wanted.has(event.type)) { clearTimeout(timer); timer = setTimeout(reload, 300); } });
    return () => { stop(); clearTimeout(timer); };
  }, [subscribe, reload, kinds]);

  const current = state.path === path;
  return { data: current ? state.data : null, error: current ? state.error : null, loading: Boolean(path) && !current, reload };
}

/** Runs one change at a time and reports the outcome. */
export function useAction(notify) {
  const [busy, setBusy] = useState(null);
  const run = async (key, work, done) => {
    if (busy) return false;
    setBusy(key);
    try {
      await work();
      if (done) notify(done);
      return true;
    } catch (e) {
      notify(e.message, 'error');
      return false;
    } finally { setBusy(null); }
  };
  return [busy, run];
}

/** A page can empty itself, by deciding the last claim on it, or be gone from an old link. Then the last page that exists is shown. */
export function useLastPage(data, onPage) {
  const last = data && !data.items.length && data.total > 0 && data.page > 1 ? Math.ceil(data.total / data.size) : null; const go = useRef(onPage);
  useEffect(() => { go.current = onPage; }); useEffect(() => { if (last) go.current(last); }, [last]);
  return Boolean(last);
}
