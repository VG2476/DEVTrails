import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { liveUrl, staff } from '../api/client';
import { recording } from '../api/recorded';
import { LiveContext } from './live';

/** One live stream for the whole site. If it breaks, pages refresh every 15 seconds until it is back. */
export function LiveProvider({ children }) {
  const [status, setStatus] = useState(recording.isOn() ? 'recorded' : 'polling');
  const listeners = useRef(new Set());

  useEffect(() => {
    if (recording.isOn()) return undefined;
    let source, timer, stopped = false, wait = 3000;
    const connect = async () => {
      try {
        // Each connection needs a new one-time ticket, so we reconnect ourselves.
        const { ticket } = await staff.post('/live/ticket');
        if (stopped) return;
        source = new EventSource(liveUrl(ticket));
        source.onopen = () => { wait = 3000; setStatus('live'); };
        source.onmessage = (e) => { const event = JSON.parse(e.data); listeners.current.forEach((fn) => fn(event)); };
        source.onerror = () => { source.close(); again(); };
      } catch { if (!stopped) again(); }
    };
    const again = () => { setStatus('polling'); clearTimeout(timer); timer = setTimeout(connect, wait); wait = Math.min(wait * 2, 30000); };
    connect();
    return () => { stopped = true; clearTimeout(timer); source?.close(); };
  }, []);

  // Must stay the same function when the status changes, or pages re-subscribe and drop an update that is waiting.
  const subscribe = useCallback((fn) => { listeners.current.add(fn); return () => listeners.current.delete(fn); }, []);
  const value = useMemo(() => ({ status, subscribe }), [status, subscribe]);
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}
