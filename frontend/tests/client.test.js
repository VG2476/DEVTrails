import { http, HttpResponse } from 'msw';
import { ApiError, isServerUp, staff } from '../src/api/client';
import { API, server } from './server';

const signIn = () => staff.saveSession({ access_token: 'old', refresh_token: 'r1', role: 'admin', name: 'Asha' });

test('an expired login is refreshed once and shared by parallel requests', async () => {
  signIn();
  let refreshes = 0;
  server.use(
    http.get(API + '/thing', ({ request }) => request.headers.get('authorization') === 'Bearer new' ? HttpResponse.json({ ok: 1 }) : HttpResponse.json({ detail: 'Please log in again' }, { status: 401 })),
    http.post(API + '/auth/refresh', () => { refreshes += 1; return HttpResponse.json({ access_token: 'new', role: 'admin' }); }));
  expect(await Promise.all([staff.get('/thing'), staff.get('/thing'), staff.get('/thing')])).toEqual([{ ok: 1 }, { ok: 1 }, { ok: 1 }]);
  expect(refreshes).toBe(1);
});

test('a login that cannot be refreshed is ended', async () => {
  signIn();
  server.use(http.get(API + '/thing', () => HttpResponse.json({ detail: 'x' }, { status: 401 })), http.post(API + '/auth/refresh', () => HttpResponse.json({ detail: 'x' }, { status: 401 })));
  await expect(staff.get('/thing')).rejects.toThrow(ApiError);
  expect(staff.session()).toBeNull();
});

test('a login that cannot be checked right now is kept, because an outage must not log people out', async () => {
  signIn(); let down = true;
  server.use(http.get(API + '/thing', ({ request }) => (request.headers.get('authorization') === 'Bearer new' ? HttpResponse.json({ ok: 1 }) : HttpResponse.json({ detail: 'x' }, { status: 401 }))),
    http.post(API + '/auth/refresh', () => (down ? HttpResponse.json({ detail: 'The main database is unavailable' }, { status: 503 }) : HttpResponse.json({ access_token: 'new', role: 'admin' }))));
  await expect(staff.get('/thing')).rejects.toThrow(/try again/i);
  expect(staff.session()?.refresh_token).toBe('r1'); down = false;
  expect(await staff.get('/thing')).toEqual({ ok: 1 });
});

test('reading is tried again after a network failure, but a change never is', async () => {
  signIn();
  let reads = 0, writes = 0;
  server.use(http.get(API + '/thing', () => (++reads === 1 ? HttpResponse.error() : HttpResponse.json({ ok: 1 }))), http.post(API + '/thing', () => { writes += 1; return HttpResponse.error(); }));
  expect(await staff.get('/thing')).toEqual({ ok: 1 });
  await expect(staff.post('/thing', {})).rejects.toThrow(/reach/i);
  expect([reads, writes]).toEqual([2, 1]);
});

test("the server's own explanation is shown", async () => {
  signIn();
  server.use(http.post(API + '/thing', () => HttpResponse.json({ detail: 'Only a held payout can be sent again' }, { status: 409 })));
  await expect(staff.post('/thing')).rejects.toThrow('Only a held payout can be sent again');
});

test('a server that is switched off is noticed within 5 seconds, not after the full 20', async () => {
  const limits = vi.spyOn(AbortSignal, 'timeout').mockReturnValue(undefined);
  server.use(http.get(API + '/health', () => HttpResponse.error()));
  expect(await isServerUp()).toBe(false);
  expect(limits).toHaveBeenCalledWith(5000);
  limits.mockRestore();
});
