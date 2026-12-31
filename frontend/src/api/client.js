/**
 * The only place that talks to the backend. It adds the login, refreshes it once when it
 * expires, and retries reads after a network failure. A request that changes data is never repeated.
 */
import { recording } from './recorded';

const BASE = `${import.meta.env.VITE_API_URL || ''}/api/v1`;
const TIMEOUT_MS = 20000;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

const listeners = new Set();
let readOnly = false;
export const onChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
const changed = () => listeners.forEach((fn) => fn());
export const isReadOnly = () => readOnly;
const setReadOnly = (value) => { if (value !== readOnly) { readOnly = value; changed(); } };

async function send(path, method, body, headers, limit = TIMEOUT_MS) {
  const options = { method, headers: { ...headers }, signal: AbortSignal.timeout(limit) };
  if (body !== undefined) { options.body = JSON.stringify(body); options.headers['Content-Type'] = 'application/json'; }
  try {
    return await fetch(new URL(BASE + path, window.location.origin), options);
  } catch {
    throw new ApiError("Can't reach the server. Check your connection and try again.", 0);
  }
}

async function unpack(response) {
  setReadOnly(response.headers.get('x-read-only') === 'true');
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (response.ok) return data;
  const detail = data?.detail;
  const message = Array.isArray(detail) ? detail.map((d) => d.msg.replace(/^Value error, /, '')).join('. ') : detail;
  throw new ApiError(message || `The server answered with an error (${response.status}).`, response.status);
}

class Client {
  constructor(key) { this.key = key; this.refreshing = null; }

  session() { try { return JSON.parse(localStorage.getItem(this.key)); } catch { return null; } }
  saveSession(s) { localStorage.setItem(this.key, JSON.stringify(s)); changed(); }
  endSession() { localStorage.removeItem(this.key); changed(); }
  reset() { this.refreshing = null; }

  headers() { const s = this.session(); return s ? { Authorization: `Bearer ${s.access_token}` } : {}; }

  async request(method, path, body) {
    if (recording.isOn()) return recording.answer(method, path, body);
    let response;
    try {
      response = await send(path, method, body, this.headers());
    } catch (e) {
      if (method !== 'GET') throw e;
      response = await send(path, method, body, this.headers());
    }
    // 401 means the request was refused before anything happened, so sending it again is safe.
    if (response.status === 401 && this.session()?.refresh_token) {
      const renewed = await this.refresh();
      if (renewed === null) throw new ApiError("The server can't check your login right now. Please try again soon.", 503);
      if (renewed) response = await send(path, method, body, this.headers());
    }
    if (response.status === 401 && this.session()) this.endSession();
    return unpack(response);
  }

  /** Several requests can fail together; they all wait for the same refresh. False means the login is over, null that nobody could tell. */
  refresh() {
    this.refreshing ||= (async () => {
      const s = this.session();
      const response = await send('/auth/refresh', 'POST', { refresh_token: s.refresh_token }).catch(() => null);
      if (!response?.ok) return response?.status === 401 ? false : null;
      this.saveSession({ ...s, ...(await response.json()) });
      return true;
    })().finally(() => { this.refreshing = null; });
    return this.refreshing;
  }

  get(path) { return this.request('GET', path); }
  /** A picture that needs the login, as an address an <img> can use. */
  async image(path) {
    if (recording.isOn()) return recording.answer('GET', path);
    const response = await send(path, 'GET', undefined, this.headers());
    if (!response.ok) throw new ApiError('The picture could not be loaded.', response.status);
    return URL.createObjectURL(await response.blob());
  }
  post(path, body = {}) { return this.request('POST', path, body); }
  put(path, body) { return this.request('PUT', path, body); }
  delete(path) { return this.request('DELETE', path); }

  async login(path, body) { this.saveSession(await unpack(await send(path, 'POST', body))); }

  async logout() {
    const s = this.session();
    this.endSession();
    if (s?.refresh_token) await send('/auth/logout', 'POST', { refresh_token: s.refresh_token }).catch(() => {});
  }
}

export const staff = new Client('gk.staff');
export const worker = new Client('gk.worker');
export const resetClients = () => { staff.reset(); worker.reset(); recording.stop(); readOnly = false; };

/** Uses the token from a private link instead of a login. */
export const forLink = (token) => {
  const request = async (method, path, body) => unpack(await send(path, method, body, { 'X-Share-Token': token }));
  return { get: (path) => request('GET', path), post: (path, body = {}) => request('POST', path, body) };
};

export const liveUrl = (ticket) => `${BASE}/live?ticket=${encodeURIComponent(ticket)}`;
export const isServerUp = async () => {
  try { return (await send('/health', 'GET', undefined, undefined, 5000)).headers.get('content-type')?.includes('json') ?? false; } catch { return false; }
};
