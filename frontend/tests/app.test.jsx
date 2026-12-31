import { readFileSync } from 'node:fs';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { API, dashboard, json, payout, server, zone } from './server';

const open = (path, role = 'admin') => {
  if (role) staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role, name: 'Asha' });
  return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
};

test('a visitor without a login is sent to the login page', async () => {
  open('/dashboard', null);
  expect(await screen.findByRole('button', { name: /sign in/i })).toBeInTheDocument();
});

test('wrong password shows the reason; the right one opens the dashboard', async () => {
  open('/login', null);
  await userEvent.type(await screen.findByLabelText(/email/i), 'a@b.cc');
  await userEvent.type(screen.getByLabelText(/^password/i), 'bad');
  await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
  expect(await screen.findByText('Wrong email or password')).toBeInTheDocument();
  await userEvent.clear(screen.getByLabelText(/^password/i));
  await userEvent.type(screen.getByLabelText(/^password/i), 'good');
  await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
  expect(await screen.findByText('187')).toBeInTheDocument();
});

test('dashboard shows API numbers and warns about a high loss ratio', async () => {
  open('/dashboard');
  expect(await screen.findByText('187')).toBeInTheDocument();
  expect(screen.getByText('85%')).toBeInTheDocument();
  expect(screen.getByRole('alert')).toHaveTextContent(/above the 80% limit/i);
});

test('an error offers a retry that works', async () => {
  let calls = 0;
  server.use(http.get(API + '/dashboard', () => (++calls === 1 ? HttpResponse.json({ detail: 'The database is resting' }, { status: 500 }) : HttpResponse.json(dashboard))));
  open('/dashboard');
  expect(await screen.findByText('The database is resting')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: /try again/i }));
  expect(await screen.findByText('187')).toBeInTheDocument();
});

test('"Live" is shown only once the live stream is really open', async () => {
  open('/dashboard');
  expect(await screen.findByText(/refreshing every 15 s/i)).toBeInTheDocument();
  await waitFor(() => expect(EventSource.all).toHaveLength(1));
  EventSource.all[0].onopen();
  expect(await screen.findByText(/^live$/i)).toBeInTheDocument();
  EventSource.all[0].onerror();
  expect(await screen.findByText(/refreshing every 15 s/i)).toBeInTheDocument();
});

test('a live update refreshes the numbers on screen', async () => {
  let workers = 187;
  server.use(http.get(API + '/dashboard', () => HttpResponse.json({ ...dashboard, active_workers: workers })));
  open('/dashboard');
  await screen.findByText('187');
  await waitFor(() => expect(EventSource.all).toHaveLength(1));
  EventSource.all[0].onopen();
  workers = 188;
  EventSource.all[0].onmessage({ data: '{"type":"claims"}' });
  expect(await screen.findByText('188', {}, { timeout: 3000 })).toBeInTheDocument();
});

test('a held payout can be sent again, and only by an admin', async () => {
  let sent = 0;
  server.use(http.post(API + '/payouts/p1/retry', () => { sent += 1; return HttpResponse.json({ status: 'queued' }); }));
  const page = open('/payouts');
  await userEvent.click(await screen.findByRole('button', { name: /send again/i }));
  expect(await screen.findByText(/payout queued/i)).toBeInTheDocument();
  expect(sent).toBe(1);
  page.unmount();
  open('/payouts', 'demo');
  expect((await screen.findAllByText(payout.worker)).length).toBeGreaterThan(0);
  expect(screen.queryByRole('button', { name: /send again/i })).not.toBeInTheDocument();
});

test('an empty list says so', async () => {
  server.use(json('/payouts', { total: 0, page: 1, size: 20, items: [], by_status: {} }));
  open('/payouts');
  expect(await screen.findByText(/no payouts/i)).toBeInTheDocument();
});

test('demo console turns a step green only when the API says it happened', async () => {
  let done = 0;
  const names = ['Disruption detected', 'Claims created', 'Payouts sent'];
  server.use(http.post(API + '/demo/storm', () => HttpResponse.json({ id: 'run1' }, { status: 202 })),
    http.get(API + '/demo/storm/run1', () => HttpResponse.json({ id: 'run1', pincode: '560034', kind: 'storm', claims: 12, assessed: 0, review: 0, blocked: 0, payouts: 0, paid_count: 0, paid_amount: 0, messages: 0, finished: done === 3, steps: names.map((name, i) => ({ name, done: i < done })) })));
  open('/demo');
  await userEvent.click(await screen.findByRole('button', { name: 'Start' }));
  const step = (await screen.findByText('Claims created')).closest('li');
  expect(within(step).getByLabelText('waiting')).toBeInTheDocument();
  done = 2;
  await waitFor(() => expect(within(screen.getByText('Claims created').closest('li')).getByLabelText('done')).toBeInTheDocument(), { timeout: 3000 });
  expect(within(screen.getByText('Payouts sent').closest('li')).getByLabelText('waiting')).toBeInTheDocument();
});

test('the chat simulator sends what is typed and shows the reply', async () => {
  const messages = [];
  server.use(json('/chat/contacts', [{ phone: '+910000000084', label: '+91******0084', name: 'Kavya Sharma', area: 'Indiranagar', city: 'Bengaluru', language: 'en' }]),
    http.get(API + '/chat/:phone/messages', () => HttpResponse.json({ offline: false, messages })),
    http.post(API + '/chat/inbound', async ({ request }) => {
      const { text } = await request.json();
      messages.push({ id: 1, direction: 'in', channel: 'simulator', kind: 'chat', body: text, buttons: [], status: 'read', created_at: '2026-12-30T08:00:00Z' }, { id: 2, direction: 'out', channel: 'simulator', kind: 'help', body: 'GigKavach commands', buttons: [{ label: 'Status', send: 'STATUS' }], status: 'delivered', created_at: '2026-12-30T08:00:01Z' });
      return HttpResponse.json({ status: 'received' }, { status: 202 });
    }));
  open('/simulator');
  await userEvent.click(await screen.findByRole('button', { name: /Kavya Sharma/ }));
  await userEvent.type(await screen.findByPlaceholderText(/type a message/i), 'HELP{Enter}');
  expect(await screen.findByText('GigKavach commands')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Status' })).toBeInTheDocument();
});

test('a private link opens without a login and sends its token', async () => {
  let token;
  server.use(http.get(API + '/me/history', ({ request }) => { token = request.headers.get('x-share-token'); return HttpResponse.json([]); }));
  open('/link/abc123/history', null);
  expect(await screen.findByText(/no claims yet/i)).toBeInTheDocument();
  expect(token).toBe('abc123');
});

test('a dead link explains itself', async () => {
  server.use(json('/me/profile', { detail: 'This link has expired. Ask for a new one in chat.' }, 401));
  open('/link/abc123/profile', null);
  expect(await screen.findByText(/this link has expired/i)).toBeInTheDocument();
});

test('when the server is off, the recorded run can be opened and is labelled', async () => {
  server.use(http.get(API + '/health', () => HttpResponse.error()),
    http.get('http://localhost:3000/recorded.json', () => HttpResponse.json({ recorded_at: '2026-12-30T08:00:00Z', get: { '/dashboard': { ...dashboard, active_workers: 155 }, '/zones': [zone], '/health/detail': null, '/notifications': [] }, storm: [] })));
  open('/login', null);
  await userEvent.click(await screen.findByRole('button', { name: /recorded/i }));
  expect(await screen.findByText('155')).toBeInTheDocument();
  expect(screen.getByText(/recorded run from/i)).toBeInTheDocument();
});

test('every page shows the same symbol, and so does the browser tab', async () => {
  const outline = readFileSync('public/favicon.svg', 'utf8').match(/ d="([^"]+)"/)[1];
  const marks = () => [...document.querySelectorAll('svg[data-mark] path')].map((p) => p.getAttribute('d'));
  for (const [path, role, text] of [['/dashboard', 'admin', '187'], ['/login', null, 'Email address'], ['/worker', null, 'Your GigKavach page'], ['/link/abc/nowhere', null, /private link/]]) {
    localStorage.clear(); const page = open(path, role);
    await screen.findByText(text);
    expect(marks(), path).toContain(outline); page.unmount();
  }
  expect(document.body.textContent).not.toMatch(/\bGK\b/);
});

test('the flow moves only when the server reports something, and says what it was', async () => {
  open('/dashboard');
  const log = await screen.findByRole('log', { name: 'What just happened' });
  expect(log).toHaveTextContent(/nothing yet/i);
  await waitFor(() => expect(EventSource.all).toHaveLength(1));
  act(() => { EventSource.all[0].onopen(); EventSource.all[0].onmessage({ data: '{"type":"dci","pincode":"560034","score":72}' }); EventSource.all[0].onmessage({ data: '{"type":"payouts","payout_id":"p1","status":"paid"}' }); });
  await waitFor(() => expect(log).toHaveTextContent('Koramangala scored 72'));
  expect(log).toHaveTextContent('A payout was paid');
  expect(within(log).getAllByRole('listitem')).toHaveLength(2);
});

test('one dot per worker, taken from the plans the API reports', async () => {
  open('/dashboard');
  const dots = await screen.findByRole('img', { name: '100 on Shield Basic, 87 on Shield Pro, 3 without cover' });
  expect(dots.querySelectorAll('i')).toHaveLength(190);
});

test('the command palette opens from the keyboard, finds pages and people, and gives focus back', async () => {
  open('/dashboard');
  await screen.findByText('187');
  const opener = screen.getByRole('button', { name: /search or jump/i }); opener.focus();
  await userEvent.keyboard('{Control>}k{/Control}');
  const box = await screen.findByRole('combobox');
  expect(box).toHaveFocus();
  await userEvent.type(box, 'kavya');
  expect(await screen.findByRole('option', { name: /Kavya Sharma/ })).toBeInTheDocument();
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('combobox')).not.toBeInTheDocument());
  expect(opener).toHaveFocus();
  await userEvent.keyboard('{Control>}k{/Control}');
  await userEvent.type(await screen.findByRole('combobox'), 'payo{Enter}');
  expect(await screen.findByRole('heading', { level: 1, name: 'Payouts' })).toBeInTheDocument();
});

test('the menu folds to icons that keep their names, and stays folded', async () => {
  const page = open('/dashboard');
  await screen.findByText('187');
  await userEvent.click(screen.getByRole('button', { name: 'Fold the menu' }));
  expect(screen.getByRole('button', { name: 'Unfold the menu' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Claims & fraud' })).toBeInTheDocument();
  page.unmount(); open('/dashboard');
  expect(await screen.findByRole('button', { name: 'Unfold the menu' })).toBeInTheDocument();
});
