import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

export const API = 'http://localhost:3000/api/v1';
export const json = (path, body, status = 200) => http.get(API + path, () => HttpResponse.json(body, { status }));
export const zone = { pincode: '560034', area: 'Koramangala', city: 'Bengaluru', lat: 12.9, lng: 77.6, score: 72, severity: 'high', signals: { weather: 100, aqi: 40, heat: 0, social: 0, platform: null }, signals_used: 4, workers: 17, official_alert: false, simulated: true, disrupted: true, detail: {}, checked_at: '2026-12-30T08:27:44Z' };
export const dashboard = { active_workers: 187, open_events: 1, in_review: 6, open_appeals: 2, on_hold: 3, waiting: 0, today: { payouts: 2961.94, count: 12 },
  last_28_days: { premiums: 1000, payouts: 850, loss_ratio: 85, loss_ratio_high: true, loss_ratio_alert: 80, average_seconds: 41.3 }, trend: [{ day: '2026-12-01', premiums: 0, payouts: 0 }, { day: '2026-12-03', premiums: 100, payouts: 50 }] };
export const health = { mysql: true, redis: true, models: { payout: true, fraud: true, premium: true }, queue: { waiting: 0, failed: 0 }, processes: [{ name: 'api:1', kind: 'api', detail: '', seen_at: '2026-12-30T08:00:00Z' }], last_check: '2026-12-30T08:27:44Z', weather_down: 0, standby: { up: true, seconds_behind: 0 }, live_signals: true, payments: 'mock', chat: 'simulator' };
export const payout = { id: 'p1', part: 'main', amount: 277.66, upi_id: 'sa****@upi', status: 'on_hold', gateway: 'mock', gateway_ref: null, attempts: 3, last_error: 'UPI failed', hold_until: null, created_at: '2026-12-30T08:28:18Z', paid_at: null, claim_id: 'c1', worker_id: 'w1', worker: 'Lakshmi Joshi', area: 'Koramangala', city: 'Bengaluru', cause: 'weather', is_simulated: true };

export const server = setupServer(
  http.post(API + '/auth/login', async ({ request }) => {
    const { password } = await request.json();
    return password === 'good' ? HttpResponse.json({ access_token: 'a1', refresh_token: 'r1', role: 'admin', name: 'Asha' }) : HttpResponse.json({ detail: 'Wrong email or password' }, { status: 401 });
  }),
  http.post(API + '/auth/logout', () => new HttpResponse(null, { status: 204 })),
  http.post(API + '/live/ticket', () => HttpResponse.json({ ticket: 't1' })),
  json('/auth/me', { id: '1', role: 'admin', name: 'Asha' }),
  json('/health', { status: 'ok' }), json('/health/detail', health), json('/dashboard', dashboard), json('/zones', [zone]), json('/notifications', []),
  json('/settings', { trigger_score: 65, loss_ratio_alert: 80, city_baseline: {}, plans: [] }), json('/analytics', { weeks: [], causes: [], cities: [], plans: [{ name: 'Shield Basic', workers: 100 }, { name: 'Shield Pro', workers: 87 }] }),
  json('/workers', { total: 190, page: 1, size: 20, items: [] }), json('/search', { workers: [{ id: 'w1', name: 'Kavya Sharma', phone: '+91******0084', area: 'Indiranagar', city: 'Bengaluru' }], zones: [], payouts: [] }),
  json('/payouts', { total: 1, page: 1, size: 20, items: [payout], by_status: { on_hold: { count: 1, amount: 277.66 } } }),
);
