import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { everyStep, heightAt, outline } from '../src/components/common/series';
import { API, server } from './server';

const weeks = [['2026-12-07', 14812, 2714.35, 9], ['2026-12-14', 14644, 5283.04, 23], ['2026-12-21', 14691, 14990.35, 50], ['2026-12-28', 995, 42109.42, 170]].map(([week, premiums, payouts, payout_count]) => ({ week, premiums, payouts, payout_count }));
const full = { weeks, causes: [{ cause: 'weather', events: 35, claims: 354, paid: 90000 }, { cause: 'heat', events: 4, claims: 34, paid: 10000 }], cities: [{ city: 'Bengaluru', claims: 240, paid: 57966.8 }, { city: 'Pune', claims: 9, paid: 900 }], plans: [{ name: 'Shield Basic', workers: 60 }, { name: 'Shield Plus', workers: 0 }, { name: 'Shield Pro', workers: 20 }] };
let asked;
const open = (data = full) => {
  asked = []; server.use(http.get(API + '/analytics', ({ request }) => { asked.push(new URL(request.url).searchParams.get('weeks')); return HttpResponse.json(data); }));
  staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role: 'admin', name: 'Asha' });
  return render(<MemoryRouter initialEntries={['/analytics']}><App /></MemoryRouter>);
};
const panel = async (name) => (await screen.findByRole('heading', { name })).closest('section');

test('a week without money is shown as zero, not skipped', () => {
  expect(everyStep([weeks[0], weeks[2]].map((w) => ({ ...w, at: w.week })), 7).map((w) => [w.at, w.payouts])).toEqual([['2026-12-07', 2714.35], ['2026-12-14', 0], ['2026-12-21', 14990.35]]);
  expect(everyStep([], 7)).toEqual([]);
});

test('the curve passes through every real total and never goes above or below its neighbours', () => {
  const points = [[0, 10], [1, 40], [2, 40], [3, 5]];
  points.forEach(([x, y]) => expect(heightAt(points, x)).toBeCloseTo(y));
  for (let x = 0; x <= 3; x += 0.05) { expect(heightAt(points, x)).toBeLessThanOrEqual(40.0001); expect(heightAt(points, x)).toBeGreaterThanOrEqual(4.9999); }
  expect(heightAt([[4, 7]], 4)).toBe(7);
});

test('as bars, the outline reaches the exact total and falls to the baseline between bars', () => {
  const line = outline([[0, 10], [1, 40]], { a: -0.5, b: 1.5, top: 40, bars: 1 }, 400, 100, 0);
  const near = (x) => line.reduce((best, p) => (Math.abs(p[0] - x) < Math.abs(best[0] - x) ? p : best));
  expect(near(100)[1]).toBeCloseTo(75); expect(near(300)[1]).toBeCloseTo(0); expect(near(200)[1]).toBeCloseTo(100);
});

test('the money chart is read week by week with the keyboard, and the table holds the same numbers', async () => {
  open(); const box = await panel('Premiums and payouts by week'); const chart = within(box).getByRole('slider', { name: 'Week' });
  expect(box).toHaveTextContent('₹45,142'); expect(box).toHaveTextContent('₹65,097');
  chart.focus(); await userEvent.keyboard('{End}{ArrowLeft}');
  expect(chart).toHaveAttribute('aria-valuetext', 'Week of 21 Dec: premiums ₹14,691, payouts ₹14,990 in 50 payouts');
  await userEvent.click(within(box).getByRole('button', { name: 'Show table' }));
  expect(within(box).getByRole('row', { name: 'Week of 21 Dec ₹14,691 ₹14,990 50' })).toBeInTheDocument();
});

test('zooming in changes the totals to the weeks shown, and can be undone', async () => {
  open(); const box = await panel('Premiums and payouts by week');
  within(box).getByRole('slider', { name: 'First week shown' }).focus(); await userEvent.keyboard('{ArrowRight}{ArrowRight}{ArrowRight}{ArrowRight}');
  expect(box).toHaveTextContent('₹15,686'); expect(box).toHaveTextContent('₹57,100'); // the last two weeks: it never closes further
  await userEvent.click(within(box).getByRole('button', { name: 'Show all weeks' }));
  expect(box).toHaveTextContent('₹45,142');
  await userEvent.click(within(box).getByRole('button', { name: 'Bars' })); expect(within(box).getByRole('button', { name: 'Bars' })).toHaveAttribute('aria-pressed', 'true');
});

test('the period filter still asks the server', async () => {
  open(); await panel('Paid by cause'); expect(asked).toEqual(['8']);
  await userEvent.click(screen.getByRole('tab', { name: '4 weeks' })); await waitFor(() => expect(asked).toEqual(['8', '4']));
});

test('causes, cities and plans show the exact numbers, also in a table', async () => {
  open();
  const causes = await panel('Paid by cause'); await userEvent.click(within(causes).getByRole('button', { name: /Extreme heat/ }));
  expect(within(causes).getByRole('button', { name: /Extreme heat/ })).toHaveTextContent('₹10,000'); expect(causes.querySelector('.rings-middle')).toHaveTextContent('10%');
  const cities = await panel('Paid by city'); expect(within(cities).getByRole('button', { name: /Pune/ })).toHaveTextContent('₹900'); // no covered area, so no marker, but never hidden
  const plans = await panel('Workers by plan'); const tiles = [...plans.querySelectorAll('.plan-tile')]; expect(tiles).toHaveLength(2);
  const area = (t) => parseFloat(t.style.width) * parseFloat(t.style.height); expect(area(tiles[0]) / area(tiles[1])).toBeCloseTo(3, 1);
  for (const [box, row] of [[causes, 'Heavy rain ₹90,000 354 35'], [cities, 'Bengaluru ₹57,967 240'], [plans, 'Shield Plus 0']]) { await userEvent.click(within(box).getByRole('button', { name: 'Show table' })); expect(within(box).getByRole('row', { name: row })).toBeInTheDocument(); }
});

test('a panel opens over the whole window, and Escape puts it back', async () => {
  open(); await panel('Paid by cause'); const button = screen.getByRole('button', { name: 'Open Paid by cause in full' });
  await userEvent.click(button); expect(screen.getByRole('dialog', { name: 'Paid by cause' })).toBeInTheDocument();
  await userEvent.keyboard('{Escape}'); expect(screen.queryByRole('dialog')).toBeNull(); expect(button).toHaveFocus();
});

test('with nothing to show, every panel says so', async () => {
  open({ weeks: [], causes: [], cities: [], plans: [{ name: 'Shield Basic', workers: 0 }] });
  for (const text of ['No premiums or payouts in this period', 'No disruptions in this period', 'No claims in this period', 'Nobody is covered right now']) expect(await screen.findByText(text)).toBeInTheDocument();
});
