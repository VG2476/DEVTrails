/**
 * The recorded run: real answers saved from the running system by scripts/record-demo.mjs.
 * It keeps the public site useful while the server is switched off.
 */
let data = null;
let stormStarted = 0;

const SILENCE = 8000;

/** Gives up when nothing arrives for a while, not after a fixed time, so a slow connection can still finish. */
async function download() {
  const stop = new AbortController();
  let timer = setTimeout(() => stop.abort(), SILENCE);
  try {
    const response = await fetch(new URL('/recorded.json', window.location.origin), { signal: stop.signal });
    if (!response.ok) throw new Error(String(response.status));
    const decoder = new TextDecoder();
    let text = '';
    for (let reader = response.body.getReader(), next = await reader.read(); !next.done; next = await reader.read()) {
      text += decoder.decode(next.value, { stream: true });
      clearTimeout(timer);
      timer = setTimeout(() => stop.abort(), SILENCE);
    }
    return JSON.parse(text);
  } finally { clearTimeout(timer); }
}

class NotRecorded extends Error {}

export const recording = {
  isOn: () => data !== null,
  recordedAt: () => data?.recorded_at,
  stop: () => { data = null; },
  async start() {
    for (let tries = 1; data === null; tries += 1) {
      try { data = await download(); } catch { if (tries === 3) throw new Error('The recording could not be loaded. Check your connection and try again.'); }
    }
  },
  async answer(method, path) {
    if (method === 'POST' && path === '/demo/storm') { stormStarted = Date.now(); return { id: 'recorded' }; }
    if (path === '/demo/storm/recorded') {
      const elapsed = Date.now() - stormStarted;
      return data.storm.findLast((frame) => frame.ms <= elapsed)?.body ?? data.storm[0].body;
    }
    if (method === 'GET' && path in data.get) return data.get[path];
    throw new NotRecorded(method === 'GET' ? "This part isn't in the recording. It works when the live server is on." : "This is a recording, so nothing can be changed. It works when the live server is on.");
  },
};
