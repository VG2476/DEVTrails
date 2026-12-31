import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { API, health, json, server } from './server';

const hours = Array.from({ length: 24 }, (_, i) => ({ at: `2026-12-30T${String(i).padStart(2, '0')}:00:00.000Z`, count: i === 20 ? 13 : 0 }));
const queue = (topic, over) => ({ topic, waiting: 0, later: 0, failed: 0, done: 0, oldest: 0, ...over });
const well = { status: 'ok', problems: [], checked_at: '2026-12-30T23:30:00.000Z', health, payouts: { count: 13, typical: 0.8, slow: 2.4, hours }, stuck: 0, errors_last_hour: 0, errors: [],
  queues: [queue('zones', { done: 240 }), queue('claims'), queue('payouts', { waiting: 4, oldest: 95 }), queue('messages')] };
const open = (data = well) => { server.use(json('/monitoring', data)); staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role: 'admin', name: 'Asha' }); return render(<MemoryRouter initialEntries={['/system']}><App /></MemoryRouter>); };
const card = async (name) => (await screen.findByRole('heading', { name })).closest('section');

test('when all is well the page says so and shows the speed of real payouts', async () => {
  open(); expect(await screen.findByText('Everything is working')).toBeInTheDocument();
  expect(screen.getByText('Typical payout').parentElement).toHaveTextContent('0.8 s'); expect(screen.getByText('Slowest 5%').parentElement).toHaveTextContent('2.4 s or more');
  expect(screen.getByText('Jobs waiting', { selector: '.rail-label' }).parentElement).toHaveTextContent('4'); expect(screen.getByText('Oldest waiting job').parentElement).toHaveTextContent('2 min');
});

test('problems are listed with their weight in words', async () => {
  open({ ...well, status: 'bad', problems: [{ level: 'bad', text: 'No worker is running.' }, { level: 'warn', text: 'Redis is off.' }] });
  const items = within(await card('Needs attention')).getAllByRole('listitem');
  expect(items.map((i) => i.textContent)).toEqual(['UrgentNo worker is running.', 'WarningRedis is off.']); expect(screen.queryByText('Everything is working')).toBeNull();
});

test('with no payouts there is no made-up speed', async () => {
  open({ ...well, payouts: { count: 0, typical: null, slow: null, hours: hours.map((h) => ({ ...h, count: 0 })) } });
  expect((await screen.findByText('Typical payout')).parentElement).toHaveTextContent('–'); expect(within(await card('Payouts sent by hour')).getByText('No payouts in the last 24 hours')).toBeInTheDocument();
});

test('the hourly chart can be read as a table', async () => {
  open(); const box = await card('Payouts sent by hour'); await userEvent.click(within(box).getByRole('button', { name: 'Show table' }));
  expect(within(box).getAllByRole('row')).toHaveLength(25); expect(within(box).getByRole('cell', { name: '13' })).toBeInTheDocument();
});

test('queues and errors are named in plain words', async () => {
  open({ ...well, errors: [{ source: 'job', place: 'payouts.send', error: 'TimeoutError', times: 3, last_at: '2026-12-30T22:00:00.000Z' }] });
  const errors = await card('Errors in the last 7 days'); expect(errors).toHaveTextContent('TimeoutError'); expect(errors).toHaveTextContent('Background job: payouts.send'); expect(errors).toHaveTextContent('3 times');
  expect(await card('Queues')).toHaveTextContent('Area checks');
});

test('an old reading is never passed off as the present', async () => {
  let up = true; server.use(json('/monitoring', well)); open(); await screen.findByText('Everything is working');
  server.use(http.get(API + '/monitoring', () => { up = false; return HttpResponse.json({ detail: 'Resting' }, { status: 503 }); }));
  await userEvent.click(screen.getByRole('button', { name: 'Check now' }));
  expect(await screen.findByText(/can't be reached right now/)).toBeInTheDocument(); expect(up).toBe(false); expect(screen.queryByText('Everything is working')).toBeNull();
});

test('a serious problem in the bell opens this page', async () => {
  server.use(json('/notifications', [{ kind: 'system', text: 'No worker is running.', at: '2026-12-30T23:00:00.000Z', simulated: false }]));
  open(); await userEvent.click(await screen.findByRole('button', { name: 'Notifications, new' })); await userEvent.click(await screen.findByRole('button', { name: /No worker is running/ }));
  expect(await screen.findByRole('heading', { name: 'System', level: 1 })).toBeInTheDocument();
});
