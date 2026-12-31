import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { zoneOf } from '../src/components/cursor/zones';

const make = (html) => { document.body.innerHTML = html; return (q) => zoneOf(document.querySelector(q)); };
afterEach(() => { document.body.innerHTML = ''; document.documentElement.className = ''; vi.unstubAllGlobals(); });

test('the cursor says what the thing under it does, and never promises a click that does nothing', () => {
  const at = make(`<div class="risk-place leaflet-container" id="map"><i></i></div><div class="money-plot" id="plot"></div><div class="range-end" id="end"></div>
    <div class="st-board" id="board"><button class="person" id="card"><b>Asha</b></button><div class="person" id="still"></div></div>
    <div class="matrix"><button id="cell"></button></div><table><tbody><tr class="pay-row" id="row"><td>x<button id="history">History</button></td></tr></tbody></table>
    <a class="side-link" id="nav" href="/x">Payouts</a><p id="words">Words</p>`);
  expect(at('#map i')).toMatchObject({ mode: 'aim', label: 'Explore' }); expect(at('#plot')).toMatchObject({ mode: 'point' }); expect(at('#end')).toMatchObject({ mode: 'side' });
  expect(at('#board')).toMatchObject({ mode: 'drag', label: 'Drag' }); expect(at('#card b')).toMatchObject({ mode: 'drag', label: 'View' }); expect(at('#still')).toMatchObject({ mode: 'drag', label: 'Drag' });
  expect(at('#cell')).toMatchObject({ mode: 'frame', label: 'Inspect' }); expect(at('#history')).toMatchObject({ mode: 'wrap' });
  const row = at('#row td'); expect(row.mode).toBe('frame'); expect(row.label).toBeUndefined(); // the row itself opens nothing
  expect(at('#nav')).toMatchObject({ mode: 'nav' }); expect(at('#words')).toMatchObject({ mode: 'free' });
});

test('writing, choosing and switched-off controls keep the normal cursor', () => {
  const at = make('<input id="a"><textarea id="b"></textarea><select id="c"></select><button id="d" disabled><i></i></button><input id="e" type="range"><div id="f" contenteditable="true"></div><div class="st-lens" id="g"></div>');
  for (const id of 'abcdefg') expect(at(`#${id}`), id).toMatchObject({ mode: 'off' });
});

const media = (off) => vi.stubGlobal('matchMedia', (q) => ({ matches: q.includes('hover: hover') ? !off.includes('touch') : off.includes(q.match(/\((\S+):/)[1]), addEventListener() {}, removeEventListener() {} }));
const open = () => { staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role: 'admin', name: 'Asha' }); return render(<MemoryRouter initialEntries={['/dashboard']}><App /></MemoryRouter>); };
const cursor = () => document.querySelector('.cur');

test('it appears for a mouse, is hidden from screen readers, and can be switched off for good in the palette', async () => {
  media([]); const page = open(); await screen.findByText('187'); await vi.waitFor(() => expect(cursor()).not.toBeNull()); expect(cursor()).toHaveAttribute('aria-hidden', 'true');
  await userEvent.keyboard('{Control>}k{/Control}'); await userEvent.type(await screen.findByRole('combobox'), 'plain cursor{Enter}');
  await vi.waitFor(() => expect(cursor()).toBeNull()); expect(document.documentElement).not.toHaveClass('gk-cursor'); page.unmount(); open(); await screen.findByText('187'); expect(cursor()).toBeNull();
});

test.each([['touch'], ['prefers-reduced-motion'], ['forced-colors']])('with %s the normal cursor stays', async (why) => {
  media([why]); open(); await screen.findByText('187'); await new Promise((r) => setTimeout(r, 50)); expect(cursor()).toBeNull(); expect(document.documentElement).not.toHaveClass('gk-cursor');
});
