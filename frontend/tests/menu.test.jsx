import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { API, dashboard, json, server } from './server';

const open = (path = '/dashboard', role = 'admin') => { staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role, name: 'Asha' }); return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>); };
const link = (name) => screen.getByRole('link', { name });
const peek = () => document.querySelector('.peek');

test('the menu has three named groups and still reaches every page', async () => {
  open(); await screen.findByText('187');
  const pages = (group) => within(screen.getByRole('list', { name: group })).getAllByRole('link').map((a) => a.getAttribute('href'));
  expect(pages('Monitor')).toEqual(['/dashboard', '/heatmap', '/fraud', '/system']);
  expect(pages('Financial')).toEqual(['/payouts', '/analytics']);
  expect(pages('Workspace')).toEqual(['/workers', '/demo', '/simulator', '/settings']);
  expect(link('Dashboard')).toHaveAttribute('aria-current', 'page');
});

test('the counters are what the dashboard API says needs a person, and the page names stay the same', async () => {
  open(); await screen.findByText('187');
  await waitFor(() => expect(link('Claims & fraud')).toHaveAccessibleDescription(/6 claims to review, 2 open appeals/));
  expect(link('Heatmap')).toHaveAccessibleDescription(/1 disruption open/); expect(link('Payouts')).toHaveAccessibleDescription(/3 on hold/);
  expect(link('Claims & fraud').querySelector('.side-count')).toHaveTextContent('8'); expect(link('Payouts').querySelector('.side-count')).toHaveTextContent('3');
  expect(link('Workers').querySelector('.side-count')).toBeNull();
});

test('nothing waiting means no counter, and a failed request never becomes a zero', async () => {
  server.use(json('/dashboard', { ...dashboard, open_events: 0, in_review: 0, open_appeals: 0, on_hold: 0 }));
  const page = open(); await screen.findByText('187'); expect(document.querySelector('.side-count')).toBeNull(); expect(link('Heatmap')).toHaveAccessibleDescription(/0 disruptions open/); page.unmount();
  server.use(json('/dashboard', { detail: 'Resting' }, 500)); open(); await screen.findByText('Resting');
  expect(document.querySelector('.side-count')).toBeNull(); expect(link('Heatmap')).toHaveAccessibleDescription('Scores on the map');
});

test('the menu and the dashboard share one request, and a live event updates both', async () => {
  let calls = 0; let review = 6;
  server.use(http.get(API + '/dashboard', () => { calls += 1; return HttpResponse.json({ ...dashboard, in_review: review }); }));
  open(); await screen.findByText('187'); await waitFor(() => expect(EventSource.all).toHaveLength(1)); expect(calls).toBe(1);
  await act(async () => EventSource.all[0].onopen()); review = 9; EventSource.all[0].onmessage({ data: '{"type":"claims"}' });
  await waitFor(() => expect(link('Claims & fraud').querySelector('.side-count')).toHaveTextContent('11'), { timeout: 3000 });
});

test('pointing at a page, or reaching it by keyboard, shows a preview that Escape closes', async () => {
  localStorage.setItem('gk.menu', 'folded'); open(); await screen.findByText('187');
  await userEvent.hover(link('Payouts')); await waitFor(() => expect(peek()).toHaveTextContent('Payouts'));
  expect(peek()).toHaveTextContent('Money sent and on hold'); expect(peek()).toHaveTextContent('12paid today'); expect(peek()).toHaveTextContent('3on hold');
  await userEvent.keyboard('{Escape}'); await waitFor(() => expect(peek()).toBeNull());
  await userEvent.hover(link('Claims & fraud')); await waitFor(() => expect(peek()).toHaveTextContent('6claims to review')); await userEvent.unhover(link('Claims & fraud')); await waitFor(() => expect(peek()).toBeNull());
});

test('on a phone the menu closes with Escape and gives focus back', async () => {
  open(); await screen.findByText('187'); const opener = screen.getByRole('button', { name: /menu/i, expanded: false }); await userEvent.click(opener);
  expect(screen.getByRole('button', { name: 'Close menu' })).toHaveFocus(); await userEvent.keyboard('{Escape}');
  expect(opener).toHaveFocus(); expect(opener).toHaveAttribute('aria-expanded', 'false');
});

test('the command palette lists the pages in the same groups', async () => {
  open(); await screen.findByText('187'); await userEvent.keyboard('{Control>}k{/Control}'); await screen.findByRole('combobox');
  for (const [group, page] of [['Monitor', /Claims & fraud/], ['Financial', /Analytics/], ['Workspace', /Chat simulator/]]) expect(within(screen.getByRole('group', { name: group })).getByRole('option', { name: page })).toBeInTheDocument();
});
