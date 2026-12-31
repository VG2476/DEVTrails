import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { API, json, payout, server, zone } from './server';

const paid = { ...payout, id: 'p2', worker: 'Asha Rao', status: 'paid', amount: 120.5, gateway_ref: 'MOCK-1', attempts: 1, last_error: null, paid_at: '2026-12-30T08:28:20Z', is_simulated: false };
const step = (old_status, new_status, s) => ({ old_status, new_status, created_at: `2026-12-30T08:28:${s}Z` });
let asked;
const open = (path, role = 'admin') => {
  asked = [];
  server.use(http.get(API + '/payouts', ({ request }) => { asked.push(new URL(request.url).search); return HttpResponse.json({ total: 2, page: 1, size: 20, items: [payout, paid], by_status: { on_hold: { count: 1, amount: 277.66 }, paid: { count: 1, amount: 120.5 }, sending: { count: 2, amount: 300 }, queued: { count: 3, amount: 100 } } }); }),
    json('/payouts/p1', { id: 'p1', amount: 277.66, status: 'on_hold', last_error: 'UPI failed', attempts: [{ attempt_no: 1, outcome: 'failed', detail: 'Bank down', created_at: '2026-12-30T08:28:19Z' }], audit: [step(null, 'queued', '18.000'), step('queued', 'sending', '18.050'), step('sending', 'on_hold', '20.050')] }),
    json('/payouts/p2', { id: 'p2', amount: 120.5, status: 'paid', last_error: null, attempts: [], audit: [step(null, 'queued', '18')] }));
  staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role, name: 'Asha' });
  return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
};
const list = () => screen.getByRole('region', { name: 'All payouts' });

test('payouts open as a board; a card opens the inspector with the receipt and every step', async () => {
  open('/payouts'); const box = await screen.findByRole('region', { name: 'All payouts' }); expect(within(box).queryByRole('table')).toBeNull();
  await userEvent.click(await within(box).findByRole('button', { name: /Lakshmi Joshi/ })); const seen = screen.getByRole('dialog', { name: 'Payout' });
  expect(await within(seen).findByText('Payment history')).toBeInTheDocument();
  const card = seen.querySelector('.receipt'); for (const text of ['₹277.66', 'On hold', 'sa****@upi', 'Simulated', 'UPI failed']) expect(card).toHaveTextContent(text); expect(card).not.toHaveTextContent('Receipt');
  const steps = within(seen).getByRole('list', { name: 'Status changes' }); expect(within(steps).getAllByRole('listitem').map((l) => l.querySelector('b').textContent)).toEqual(['Queued', 'Sending', 'On hold']); expect(steps).toHaveTextContent('2 s later');
  expect(seen).toHaveTextContent('Bank down'); expect(within(seen).getByRole('button', { name: 'Send again' })).toBeInTheDocument();
});

test('the table keeps every column, and a row opens for the rest', async () => {
  open('/payouts'); await within(await screen.findByRole('region', { name: 'All payouts' })).findByRole('button', { name: /Lakshmi Joshi/ }); await userEvent.click(within(list()).getByRole('button', { name: 'Table' }));
  expect(within(list()).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Worker', 'Cause', 'Amount', 'Status', 'Time', 'Reference', '']);
  const row = within(list()).getByRole('row', { name: /Asha Rao/ }); expect(row).toHaveTextContent('MOCK-1'); const more = within(row).getByRole('button', { name: 'More about Asha Rao' }); expect(more).toHaveAttribute('aria-expanded', 'false');
  await userEvent.click(more); expect(more).toHaveAttribute('aria-expanded', 'true'); expect(within(list()).getByText('Tries').nextSibling).toHaveTextContent('1');
  await userEvent.click(within(row).getByRole('button', { name: 'History' })); expect(screen.getByRole('dialog', { name: 'Payout' }).querySelector('.receipt')).toHaveTextContent('Receipt');
});

test('each square of the matrix is one real payout, and can be reached with the arrow keys', async () => {
  open('/payouts'); const field = await screen.findByRole('group', { name: 'Latest payouts, newest first' }); const cells = within(field).getAllByRole('button'); expect(cells).toHaveLength(2);
  expect(cells[1]).toHaveAccessibleName('₹120.50 to Asha Rao, Paid'); cells[0].focus(); await userEvent.keyboard('{ArrowRight}'); expect(cells[1]).toHaveFocus();
  expect(field.closest('section')).toHaveTextContent('Heavy rain, Koramangala'); await userEvent.keyboard('{Enter}'); expect(screen.getByRole('dialog', { name: 'Payout' })).toBeInTheDocument();
});

test('the lifecycle shows the real counts, filters the list, and lights up only on a live event', async () => {
  open('/payouts'); const life = await screen.findByRole('region', { name: 'How a payout travels' }); await waitFor(() => expect(within(life).getByRole('button', { name: /On hold/ })).toHaveTextContent('1'));
  expect(within(life).getByText('Queued').parentElement).toHaveTextContent('3'); expect(life.querySelector('[data-lit]')).toBeNull();
  await waitFor(() => expect(EventSource.all).toHaveLength(1)); act(() => EventSource.all[0].onmessage({ data: '{"type":"payouts","payout_id":"p2","status":"paid"}' })); expect(life.querySelector('[data-lit]')).toHaveTextContent('Paid');
  await userEvent.click(within(life).getByRole('button', { name: /On hold/ })); await waitFor(() => expect(asked.some((q) => q.includes('size=20') && q.includes('status=on_hold'))).toBe(true)); expect(screen.getByRole('tab', { name: 'On hold' })).toHaveAttribute('aria-selected', 'true');
});

test('a visitor sees the history but cannot send a payout again', async () => {
  open('/payouts?open=p1', 'demo'); expect(await screen.findByText('Payment history')).toBeInTheDocument(); expect(screen.queryByRole('button', { name: 'Send again' })).toBeNull();
});

test('lists on other pages also open as a board first and remember the choice', async () => {
  server.use(json('/zones', [zone, { ...zone, pincode: '560102', area: 'HSR Layout' }])); const first = open('/heatmap');
  const box = (await screen.findByRole('heading', { name: 'All areas' })).closest('section'); expect(within(box).queryByRole('table')).toBeNull(); expect(within(box).getByRole('button', { name: /HSR Layout/ })).toBeInTheDocument();
  await userEvent.click(within(box).getByRole('button', { name: 'Table' })); expect(within(box).getAllByRole('row')).toHaveLength(3); first.unmount();
  open('/heatmap'); expect(await screen.findByRole('row', { name: /HSR Layout/ })).toBeInTheDocument();
});

test('the dashboard chart never shows a number of payouts, because the API gives none by day', async () => {
  open('/dashboard'); const box = (await screen.findByRole('heading', { name: 'Premiums and payouts' })).closest('section'); expect(box).toHaveTextContent('₹100'); expect(box).not.toHaveTextContent('Payouts made');
  await userEvent.click(within(box).getByRole('button', { name: 'Show table' })); expect(within(box).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Day', 'Premiums', 'Payouts']);
});
