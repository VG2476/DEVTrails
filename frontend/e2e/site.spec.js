import { expect, test } from '@playwright/test';

const SHOTS = process.env.SHOTS;
const API = process.env.API || ''; // the server's address, when it differs from the website's
const shot = (page, name, fullPage = true) => (SHOTS ? page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage }) : null);

/** Signs in through the page once per test process, then reuses that session: the server allows few logins a minute. */
const sessions = {};
async function signIn(page, who = 'admin') {
  if (sessions[who]) {
    await page.goto('/login');
    await page.evaluate((s) => localStorage.setItem('gk.staff', s), sessions[who]);
    await page.goto('/dashboard');
  } else {
    await page.goto('/login');
    await page.getByLabel('Email address').fill(`${who}@gigkavach.local`);
    await page.getByLabel('Password').fill(process.env[`${who.toUpperCase()}_PASSWORD`]);
    await page.getByRole('button', { name: 'Sign in' }).click();
  }
  await expect(page.getByText('Workers covered now')).toBeVisible();
  sessions[who] ??= await page.evaluate(() => localStorage.getItem('gk.staff'));
}

/** Fails the test if the page logs an error or a request fails. */
function watch(page) {
  const problems = [];
  page.on('console', (m) => m.type() === 'error' && problems.push(m.text()));
  page.on('pageerror', (e) => problems.push(String(e)));
  page.on('response', (r) => r.url().includes('/api/') && r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  return problems;
}

test('every page opens with real data and no errors', async ({ page }) => {
  const problems = watch(page);
  await signIn(page);
  await expect(page.getByText('Live', { exact: true })).toBeVisible();
  for (const [path, text] of [['dashboard', 'System health'], ['heatmap', 'All areas'], ['workers', 'in total'], ['payouts', 'in total'], ['analytics', 'Paid by cause'], ['fraud', 'Fraud model'], ['demo', 'New disruption'], ['simulator', 'Chat as an existing worker'], ['system', 'Payouts sent by hour'], ['settings', 'Failed jobs']]) {
    await page.goto(`/${path}`);
    await expect(page.getByText(text).first()).toBeVisible();
    await page.waitForLoadState('networkidle', { timeout: 4000 }).catch(() => {});
    await expect(page.getByRole('status', { name: 'Loading' })).toHaveCount(0);
    await shot(page, path);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), `${path} fits the screen`).toBe(true);
  }
  expect(problems).toEqual([]);
});

test('a new worker joins in chat, a storm hits, and the same amount shows everywhere', async ({ page }) => {
  const problems = watch(page);
  await signIn(page);
  await page.goto('/simulator');
  await page.getByRole('button', { name: 'New worker' }).click();
  await page.getByRole('button', { name: 'Sign up in one click' }).click();
  await expect(page.getByText('Signed up. Cover starts')).toBeVisible();
  await expect(page.getByText('Shield Plus').last()).toBeVisible();
  const phone = (await page.getByText('Chat simulator, as').textContent()).replace(/\D/g, '');
  await page.getByRole('button', { name: 'Skip the wait' }).click();
  await expect(page.getByText('Cover has started.')).toBeVisible();
  await shot(page, 'chat');

  await page.getByRole('link', { name: 'Demo console' }).click();
  await page.getByLabel('Type').selectOption('storm');
  await page.getByLabel('Length').selectOption('2');
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(page.getByText('Finished', { exact: true })).toBeVisible({ timeout: 40000 });
  await expect(page.getByLabel('done')).toHaveCount(6);
  await shot(page, 'storm');

  await page.getByRole('link', { name: 'Chat simulator' }).click();
  await page.getByRole('button', { name: new RegExp(`Worker ${phone.slice(-4)}`) }).click();
  await expect(page.getByAltText(/^payout card/)).toBeVisible();
  const paid = page.locator('strong').filter({ hasText: /^₹[\d.,]+, paid$/ }).last();
  await expect(paid).toBeVisible();
  const amount = (await paid.textContent()).match(/₹([\d,]+(?:\.\d+)?)/)[1].replace(/,/g, '');
  await shot(page, 'chat-paid');

  await page.goto(`/payouts?q=${phone.slice(-4)}`);
  await page.getByRole('region', { name: 'All payouts' }).getByRole('button', { name: 'Table' }).click();
  const row = page.getByRole('row').filter({ hasText: `Worker ${phone.slice(-4)}` });
  await expect(row).toHaveCount(1);
  expect(Number((await row.textContent()).match(/₹([\d,]+\.\d\d)/)[1].replace(/,/g, ''))).toBeCloseTo(Number(amount), 1);
  await row.getByRole('button', { name: 'History' }).click();
  await expect(page.getByText('Payment history')).toBeVisible();
  expect(problems).toEqual([]);
});

test('a worker signs in with a code from chat and sees only their own page', async ({ browser }) => {
  const admin = await (await browser.newContext()).newPage();
  await signIn(admin);
  await admin.goto('/simulator');
  await admin.getByRole('button', { name: /Bengaluru|Koramangala|Indiranagar/ }).filter({ hasNotText: 'Telegram' }).first().click();
  const heading = await admin.getByText('Chat simulator, as').textContent();
  const contacts = await admin.evaluate(async (api) => (await (await fetch(`${api}/api/v1/chat/contacts`, { headers: { Authorization: `Bearer ${JSON.parse(localStorage['gk.staff']).access_token}` } })).json()), API);
  const me = contacts.find((c) => heading.includes(c.name));
  const phone = await (await browser.newContext({ viewport: { width: 390, height: 844 }, geolocation: { latitude: 12.936, longitude: 77.625 }, permissions: ['geolocation'] })).newPage();
  await phone.goto('/worker');
  await phone.getByLabel('Phone number').fill(me.phone.slice(3));
  const codes = admin.getByText(/\b\d{6}\b/); const before = await codes.count();
  await phone.getByRole('button', { name: 'Send code' }).click();
  await expect.poll(() => codes.count()).toBeGreaterThan(before); // not the code from an earlier login
  const code = (await admin.getByText(/\b\d{6}\b/).last().textContent()).match(/\b\d{6}\b/)[0];
  await phone.getByLabel('Code').fill(code);
  await phone.getByRole('button', { name: 'Open my page' }).click();
  await expect(phone.getByText(`Hello, ${me.name}`)).toBeVisible();
  await expect(phone.getByText('Your cover')).toBeVisible();
  await shot(phone, 'worker-today', false);
  if (await phone.getByRole('button', { name: 'Start work' }).isVisible()) await phone.getByRole('button', { name: 'Start work' }).click();
  await expect(phone.getByText("You're in Koramangala")).toBeVisible();
  await phone.getByRole('button', { name: 'End shift' }).click();
  await expect(phone.getByRole('button', { name: 'Start work' })).toBeVisible();
  await phone.getByRole('link', { name: 'Payouts' }).click();
  await expect(phone.getByText('Your claims and payouts')).toBeVisible();
  await phone.getByRole('link', { name: 'Profile' }).click();
  await expect(phone.getByText('Trust score')).toBeVisible();
  await shot(phone, 'worker-profile', false);

  // A private link from chat opens one page with no login.
  await admin.getByRole('button', { name: 'HISTORY', exact: true }).click();
  const link = await admin.locator('a[href*="/link/"]').last().getAttribute('href');
  const stranger = await (await browser.newContext()).newPage();
  await stranger.goto(link);
  await expect(stranger.getByText('Your claims and payouts')).toBeVisible();
});

test('a demo visitor can look and simulate, but not change settings', async ({ page }) => {
  await signIn(page, 'demo');
  await page.goto('/settings');
  await expect(page.getByText('Visitors can look')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Save changes' })).toHaveCount(0);
  await page.goto('/demo');
  await expect(page.getByRole('button', { name: 'Reset demo data' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeEnabled();
});

test('pages fit a phone screen', async ({ browser }) => {
  const page = await (await browser.newContext({ viewport: { width: 390, height: 844 }, colorScheme: 'dark' })).newPage();
  await signIn(page);
  // Even a single frame that is too wide while a page loads would let the phone slide sideways.
  await page.addInitScript(() => { window.widest = 0; const look = () => { if (document.documentElement) window.widest = Math.max(window.widest, document.documentElement.scrollWidth - window.innerWidth); requestAnimationFrame(look); }; requestAnimationFrame(look); });
  for (const path of ['dashboard', 'heatmap', 'workers', 'payouts', 'fraud', 'demo', 'simulator', 'settings', 'analytics']) {
    await page.goto(`/${path}`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.getByRole('status', { name: 'Loading' })).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), path).toBeLessThanOrEqual(0);
    expect(await page.evaluate(() => window.widest), `${path}, while loading`).toBeLessThanOrEqual(0);
    if (['dashboard', 'simulator'].includes(path)) await shot(page, `phone-${path}`, false);
  }
});

test('with the server off, the recorded storm still plays', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  await page.goto('/login');
  await expect(page.getByText('The live server is switched off')).toBeVisible();
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await expect(page.getByText('Recorded run from')).toBeVisible();
  await page.getByRole('link', { name: 'Demo console' }).click();
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await expect(page.getByText('Finished', { exact: true })).toBeVisible();
  await expect(page.getByLabel('done')).toHaveCount(6);
  for (const name of ['Payouts', 'Workers', 'Heatmap', 'Analytics', 'Claims & fraud', 'Settings', 'Chat simulator']) {
    await page.getByRole('link', { name, exact: true }).click();
    await expect(page.getByRole('heading', { level: 1, name })).toBeVisible();
    await expect(page.getByRole('status', { name: 'Loading' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(0);
  }
});

test('with the server off, payouts and analytics still show the recording, and nothing can be sent', async ({ page }) => {
  await page.route('**/api/v1/**', (r) => r.abort()); const errors = []; page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/login'); await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await page.getByRole('link', { name: 'Payouts', exact: true }).first().click();
  const cells = page.getByRole('group', { name: 'Latest payouts, newest first' }).getByRole('button'); await expect(cells).toHaveCount(20);
  for (const n of [0, 19]) { await cells.nth(n).click(); await expect(page.getByRole('list', { name: 'Status changes' }).getByRole('listitem').first()).toBeVisible(); await expect(page.getByRole('button', { name: 'Send again' })).toHaveCount(0); await page.keyboard.press('Escape'); await expect(page.getByRole('dialog')).toHaveCount(0); }
  for (const name of ['Paid', 'On hold', 'Lapsed', 'All']) { await page.getByRole('tab', { name, exact: true }).click(); await expect(page.getByText(/isn't in the recording/)).toHaveCount(0); }
  await page.getByRole('link', { name: 'Analytics', exact: true }).first().click();
  for (const name of ['Premiums and payouts by week', 'Paid by cause', 'Paid by city', 'Workers by plan']) await expect(page.getByRole('heading', { name })).toBeVisible();
  await expect(page.getByText(/isn't in the recording/)).toHaveCount(0); expect(errors).toEqual([]);
});

test('leaving the story for any page never leaves an animation behind', async ({ page }) => {
  await page.goto('/'); await page.evaluate(() => localStorage.clear()); const problems = []; page.on('pageerror', (e) => problems.push(e.message));
  for (let i = 0; i < 9; i += 1) { await page.goto('/'); await page.waitForSelector('.story[data-ready]'); await page.waitForTimeout(80 + i * 7); await page.locator('.st-tile').nth(i).evaluate((el) => el.click()); await page.waitForURL(/login/); await page.waitForTimeout(120); }
  expect(problems).toEqual([]);
});

test('the pictures of the pages can never be old copies', async ({ page }) => {
  await page.goto('/'); await page.waitForSelector('.story[data-ready]'); const all = await page.locator('.st-tile img').evaluateAll((els) => [...new Set(els.map((el) => el.src))]); expect(all).toHaveLength(9);
  for (const src of all) { expect(src).toMatch(/\/assets\/\w+-[\w-]{8}\.webp$/); const r = await page.request.get(src); expect(r.headers()['content-type']).toBe('image/webp'); } // a new picture gets a new name
});

test('the story opens, moves chapter by chapter, and leads into the app', async ({ page }) => {
  const problems = watch(page);
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/Rain stops work/);
  await page.waitForSelector('.story[data-ready]:not([data-plain])');
  for (const [name, heading] of [['What the rider can’t see', 'The same street'], ['When cover starts', 'At 65'], ['One afternoon', 'One afternoon'], ['The checks', 'Four questions'], ['Follow the money', 'Follow the money'], ['Your cover', 'Choose how much'], ['Look around', 'Look around']]) {
    await page.getByRole('navigation', { name: 'Chapters' }).getByRole('button', { name }).click();
    await expect(page.getByRole('heading', { level: 2, name: heading })).toBeInViewport();
    await expect(page.locator('.st-rail [aria-current]')).toContainText(name);
  }
  const tile = page.locator('.st-tile').first(); const before = (await tile.boundingBox()).x;
  const board = await page.locator('.st-board').boundingBox(); const y = Math.min(board.y + 200, 600);
  await page.mouse.move(700, y); await page.mouse.down(); await page.mouse.move(540, y + 30, { steps: 6 }); await page.mouse.up();
  await expect(page).toHaveURL(/\/$/); // dragging doesn't open the tile under the pointer
  expect(Math.abs((await tile.boundingBox()).x - before)).toBeGreaterThan(80);
  await page.getByRole('navigation', { name: 'All pages' }).getByRole('link', { name: 'Payouts' }).click();
  await expect(page).toHaveURL(/login/);
  expect(problems).toEqual([]);
});

test('the story works with less motion, and without WebGL', async ({ browser }) => {
  const calm = await (await browser.newContext({ reducedMotion: 'reduce' })).newPage();
  await calm.goto('/');
  await calm.waitForSelector('.story[data-ready]');
  await calm.locator('.st-track time', { hasText: 'Seconds later' }).scrollIntoViewIfNeeded();
  await expect(calm.locator('.st-track time', { hasText: 'Seconds later' })).toBeInViewport();
  const plain = await (await browser.newContext()).newPage();
  await plain.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await plain.goto('/');
  await expect(plain.locator('.story[data-plain]')).toBeVisible();
  const title = await plain.getByRole('heading', { level: 1 }).boundingBox();
  expect(title.height).toBeGreaterThan(60);
});

const settled = async (page) => { let last = -1; await expect.poll(async () => { const y = await page.evaluate(() => window.scrollY); const same = y === last; last = y; return same; }, { intervals: [120] }).toBe(true); return last; };

test('the arrow keys and the arrow buttons walk through the whole story', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('.story[data-ready]');
  const seen = new Set(); const place = () => page.evaluate(() => window.scrollY * 10 + document.querySelector('.st-ride').scrollLeft); let last = 0;
  const still = async () => { let was = -1; await expect.poll(async () => { const at = await place(); const same = at === was; was = at; return same; }, { intervals: [120] }).toBe(true); return was; };
  for (let i = 0; i < 50; i += 1) {
    await page.keyboard.press('ArrowRight');
    const now = await still();
    if (now === last) break;
    expect(now).toBeGreaterThan(last); last = now;
    for (const h of await page.locator('.story :is(h2, h3)').all()) if (await h.isVisible() && await h.evaluate((el) => { const r = el.getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight; })) seen.add(await h.textContent());
  }
  expect([...seen]).toEqual(expect.arrayContaining(['The same street, seen two ways', 'At 65, cover starts working', 'Rain starts', 'The rain ends', 'The money arrives', 'Was Ravi covered?', 'Is anything unclear?', 'Approved', 'Sent once', 'Choose how much to protect', 'Look around']));
});

test('Ravi’s afternoon moves sideways with a sideways swipe, and up and down goes to the next page', async ({ page }) => {
  await page.goto('/'); await page.waitForSelector('.story[data-ready]'); const chapter = (name) => page.getByRole('navigation', { name: 'Chapters' }).getByRole('button', { name }); const now = page.locator('.st-rail [aria-current]');
  const ride = page.locator('.st-ride'); const x = () => ride.evaluate((el) => Math.round(el.scrollLeft)); const y = () => page.evaluate(() => Math.round(window.scrollY)); const pause = () => page.waitForTimeout(250);
  const come = async () => { await chapter('One afternoon').click(); await settled(page); await page.mouse.move(640, 360); await pause(); }; await come(); const y0 = await y(); expect(await x()).toBe(0);
  for (let i = 0; i < 5; i++) await page.mouse.wheel(60, 4); await expect.poll(x).toBeGreaterThan(270); expect(await y()).toBe(y0); await pause(); const x1 = await x();
  for (let i = 0; i < 3; i++) await page.mouse.wheel(-60, -4); await expect.poll(x).toBeLessThan(x1 - 150); expect(await y()).toBe(y0); await pause(); const x2 = await x();
  for (let i = 0; i < 9; i++) await page.mouse.wheel(4, 120); await expect(now).toContainText('The checks'); expect(Math.abs((await x()) - x2)).toBeLessThan(2); // down leaves, and nothing slides sideways
  for (const [rest, slant] of [[900, 5], [900, -5], [900, 0], [2000, 8]]) { await come(); const from = await y(); await page.mouse.wheel(40, 2); await page.waitForTimeout(rest); for (let i = 0; i < 4; i++) await page.mouse.wheel(slant, 60); await expect.poll(y, `${rest} ms after a sideways swipe, slanted ${slant}`).toBeGreaterThan(from + 200); } await come(); await page.mouse.wheel(-160, 0); await expect.poll(async () => Math.abs((await x()) - x2)).toBeLessThan(2); await pause();
  await come(); await pause(); for (let i = 0; i < 9; i++) await page.mouse.wheel(0, -120); await expect(now).toContainText('When cover starts');
  await come(); await page.mouse.down(); await page.mouse.move(340, 370, { steps: 6 }); await page.mouse.up(); await expect.poll(async () => Math.abs((await x()) - x2 - 300)).toBeLessThan(12); expect(await y()).toBe(y0); // a mouse can drag it
  const times = page.getByRole('group', { name: 'Moments of the afternoon' }); await times.getByRole('button', { name: 'Seconds later' }).click(); await expect(page.getByRole('heading', { name: 'The money arrives' })).toBeInViewport({ ratio: 1 }); await expect(times.getByRole('button', { name: 'Seconds later' })).toHaveAttribute('aria-current', 'step');
  await times.getByRole('button', { name: '2:00 PM' }).click(); await expect(page.getByRole('heading', { name: 'Rain starts' })).toBeInViewport({ ratio: 1 }); await pause(); const x3 = await x(); await page.keyboard.press('ArrowRight'); await expect.poll(x).toBeGreaterThan(x3 + 100); expect(await y()).toBe(y0);
  await page.waitForTimeout(700); await page.keyboard.press('ArrowDown'); await expect(now).toContainText('The checks');
});

test('on a phone Ravi’s afternoon can be read card by card, and it stays inside the screen', async ({ browser }) => {
  const page = await (await browser.newContext({ viewport: { width: 390, height: 700 }, isMobile: true, hasTouch: true })).newPage(); await page.goto('/'); await page.waitForSelector('.story[data-ready]');
  await page.getByRole('navigation', { name: 'Chapters' }).getByRole('button', { name: 'One afternoon' }).click(); await settled(page); const bar = await page.getByRole('group', { name: 'Moments of the afternoon' }).boundingBox();
  for (const [time, title] of [['2:00 PM', 'Rain starts'], ['4:10 PM', 'The amount is worked out'], ['Seconds later', 'The money arrives']]) {
    await page.getByRole('group', { name: 'Moments of the afternoon' }).getByRole('button', { name: time }).tap(); const card = page.locator('.st-track article', { hasText: title }); await expect(card).toBeInViewport({ ratio: 1 }); const box = await card.boundingBox(); expect(box.y + box.height, title).toBeLessThanOrEqual(bar.y + 1);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
});

test('at the end the arrows move the board, and Up and Back return', async ({ page }) => {
  await page.goto('/');
  await page.waitForSelector('.story[data-ready]');
  await page.getByRole('navigation', { name: 'Chapters' }).getByRole('button', { name: 'Look around' }).click();
  const y = await settled(page); await page.keyboard.press('ArrowRight'); await expect(page.locator('.st-board')).toBeFocused();
  const tile = page.locator('.st-tile').first(); const x = (await tile.boundingBox()).x;
  await page.keyboard.press('ArrowRight'); expect(Math.abs((await tile.boundingBox()).x - x)).toBeGreaterThan(40);
  await page.keyboard.press('ArrowUp'); expect(await settled(page)).toBeLessThan(y);
  const here = await settled(page);
  await page.getByRole('button', { name: 'Back', exact: true }).click(); expect(await settled(page)).toBeLessThan(here);
  await page.getByRole('button', { name: 'Next', exact: true }).click(); expect(await settled(page)).toBe(here);
  // A control that uses the arrows itself keeps them.
  await page.getByRole('radio', { name: /Shield Pro/ }).focus(); await page.keyboard.press('ArrowUp');
  await expect(page.getByRole('radio', { name: /Shield Plus/ })).toBeChecked(); expect(await settled(page)).toBe(here);
});

for (const [width, height] of [[1440, 800], [1920, 1080], [1280, 640], [390, 844]]) {
  test(`the street lens and its labels are never cut off at ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    await page.waitForSelector('.story[data-ready]');
    await page.getByRole('navigation', { name: 'Chapters' }).getByRole('button', { name: 'What the rider can’t see' }).click();
    await settled(page);
    const box = await page.locator('.st-lens').boundingBox(); const shown = new Set();
    const inside = (r, what) => { expect(r.x, what).toBeGreaterThanOrEqual(box.x - 1); expect(r.y, what).toBeGreaterThanOrEqual(box.y - 1); expect(r.x + r.width, what).toBeLessThanOrEqual(box.x + box.width + 1); expect(r.y + r.height, what).toBeLessThanOrEqual(box.y + box.height + 1); };
    for (const [fx, fy] of [[0.02, 0.02], [0.98, 0.02], [0.02, 0.98], [0.98, 0.98], [0.5, 0.5]]) {
      await page.mouse.move(box.x + box.width * fx, box.y + box.height * fy);
      inside(await page.locator('.st-lens-ring').boundingBox(), 'lens');
      for (const tag of await page.locator('.st-tag[data-on]').all()) { inside(await tag.boundingBox(), 'label'); shown.add(await tag.locator('span').textContent()); }
    }
    expect([...shown].sort()).toEqual(['App outages', 'Area', 'On shift, covered', 'Rain and wind']);
  });
}

test('the sign-in page says who it is for, shows a typed password, and explains a wrong one', async ({ page }) => {
  for (const [width, height] of [[390, 844], [1440, 800]]) {
    await page.setViewportSize({ width, height }); await page.goto('/login');
    await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sign in' })).toBeInViewport({ ratio: 1 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await shot(page, `login-${width}`, false);
  }
  await page.getByLabel('Password').fill('not-the-password');
  await page.getByRole('button', { name: 'Show', exact: true }).click();
  await expect(page.getByLabel('Password')).toHaveAttribute('type', 'text');
  await page.getByLabel('Email address').fill('nobody@gigkavach.local');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeEnabled();
});

test('the sign-in page and the story read the same when the computer is in dark mode', async ({ browser }) => {
  const colours = async (colorScheme, path) => {
    const page = await (await browser.newContext({ colorScheme, reducedMotion: 'reduce' })).newPage();
    await page.goto(path); await page.waitForSelector(path === '/' ? '.story[data-ready]' : '.lg');
    if (path !== '/') { await page.getByLabel('Email address').fill('nobody@gigkavach.local'); await page.getByLabel('Password').fill('wrong'); await page.getByRole('button', { name: 'Sign in' }).click(); await expect(page.getByRole('alert')).toBeVisible(); }
    return page.evaluate(() => [...document.querySelectorAll(':is(.story, .lg) :is(h1, h2, h3, p, strong, label, input:not([type=range], [type=radio]), a, button)')].map((el) => `${el.tagName} ${el.textContent.slice(0, 30)} ${getComputedStyle(el).color}`));
  };
  for (const path of ['/login', '/']) expect(await colours('dark', path)).toEqual(await colours('light', path));
});

test('the public pages are for the team, and the rider page still opens from its own address', async ({ page }) => {
  for (const path of ['/', '/login']) { await page.goto(path); await expect(page.getByText(/open the app|Email address/i).first()).toBeVisible(); await expect(page.locator('a[href^="/worker"]:not([href="/workers"])')).toHaveCount(0); }
  await page.goto('/worker'); await expect(page.getByLabel('Phone number')).toBeVisible();
});

const stormy = (page, on) => page.route('**/api/v1/zones', async (route) => { const r = await route.fetch(); const all = await r.json(); await route.fulfill({ response: r, json: all.map((z, i) => ({ ...z, disrupted: on && i === 0 })) }); });

test('the sky above each page shows its main number and real weather', async ({ page }) => {
  const problems = watch(page); await stormy(page, false); await signIn(page);
  for (const [path, label] of [['dashboard', 'Workers covered now'], ['heatmap', 'Highest score now'], ['workers', 'Workers registered'], ['payouts', 'Paid so far'], ['analytics', 'Payouts, week by week'], ['fraud', 'Waiting for review'], ['simulator', 'Everyone you can chat as'], ['settings', 'Score that starts cover']]) {
    await page.goto(`/${path}`);
    await expect(page.locator('.sky-figure')).toContainText(label);
    await expect(page.locator('.sky[data-live][data-weather="calm"]')).toBeVisible();
  }
  await page.unroute('**/api/v1/zones'); await stormy(page, true); await page.reload();
  await expect(page.locator('.sky[data-weather="storm"]')).toBeVisible();
  await expect(page.getByRole('link', { name: /Disruption open in/ })).toBeVisible();
  expect(problems).toEqual([]);
});

test('the main number stays readable with less motion and without WebGL', async ({ browser }) => {
  const calm = await (await browser.newContext({ reducedMotion: 'reduce' })).newPage(); await signIn(calm);
  await expect(calm.locator('.sky[data-live]')).toBeVisible();
  const plain = await (await browser.newContext()).newPage();
  await plain.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await signIn(plain);
  const colour = await plain.locator('.sky-value').evaluate((el) => getComputedStyle(el).color);
  expect(colour).not.toMatch(/, 0\)$/);
});

test('workers can be browsed on a board without edges, or as a table', async ({ page }) => {
  await signIn(page); await page.goto('/workers');
  const card = page.locator('.person').first(); await expect(card).toBeVisible();
  const board = await page.locator('.st-board').boundingBox(); const before = (await card.boundingBox()).x;
  await page.mouse.move(board.x + 500, board.y + 150); await page.mouse.down(); await page.mouse.move(board.x + 380, board.y + 190, { steps: 6 }); await page.mouse.up();
  await expect(page.getByRole('dialog')).toHaveCount(0); // dragging doesn't open the card under the pointer
  expect(Math.abs((await card.boundingBox()).x - before)).toBeGreaterThan(60);
  await card.focus(); await expect(card).toBeInViewport({ ratio: 1 }); await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog').locator('.st-foil')).toBeVisible(); expect((await page.getByRole('dialog').boundingBox()).y).toBe(0); await page.keyboard.press('Escape'); await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button', { name: 'Table', exact: true }).click(); await expect(page.getByRole('row').nth(5)).toBeVisible();
  await page.reload(); await expect(page.getByRole('row').nth(5)).toBeVisible(); // the choice is remembered
  await page.getByLabel('Search workers').fill('zzzz'); await expect(page.getByText('No workers match')).toBeVisible();
});

test('the lens on the map follows the pointer and can show the whole map', async ({ page }) => {
  await signIn(page); await page.goto('/heatmap');
  const map = page.getByLabel('Map of covered areas'); await map.scrollIntoViewIfNeeded(); const box = await map.boundingBox(); const lens = page.locator('.risk-ring');
  await page.mouse.move(box.x + 200, box.y + 200); const a = await lens.boundingBox(); await page.mouse.move(box.x + 420, box.y + 200); const b = await lens.boundingBox();
  expect(Math.round(b.x - a.x)).toBe(220);
  await page.getByRole('button', { name: 'Whole map' }).click(); await expect(lens).toBeHidden(); await expect(page.locator('.risk[data-mode="all"]')).toBeVisible();
  await page.getByRole('button', { name: 'Map only' }).click(); await expect(page.locator('.risk')).toBeHidden();
});

test('claims to review stack up, and a payout opens in the inspector', async ({ page }) => {
  await signIn(page); await page.goto('/fraud');
  await expect(page.locator('.case').or(page.getByText('Nothing is waiting for review')).first()).toBeVisible();
  if (await page.locator('.case').count() > 3) {
    await expect(page.locator('html.dark')).toBeAttached(); // the cards stay light, so their words must stay dark
    await expect.poll(() => page.getByRole('button', { name: 'Reject' }).first().evaluate((el) => getComputedStyle(el).color)).toBe('rgb(12, 37, 64)');
    await page.locator('.case').nth(3).evaluate((el) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 60));
    const tops = await page.locator('.case').evaluateAll((all) => all.slice(0, 3).map((el) => el.getBoundingClientRect().top));
    expect(Math.min(...tops)).toBeGreaterThan(50); expect(Math.max(...tops)).toBeLessThan(160);
  }
  await page.goto('/payouts'); const cell = page.getByRole('group', { name: 'Latest payouts, newest first' }).getByRole('button').first(); await cell.click();
  const seen = page.getByRole('dialog', { name: 'Payout' }); await expect(seen.locator('.receipt')).toBeVisible(); await expect(seen.getByRole('list', { name: 'Status changes' }).getByRole('listitem').first()).toBeVisible();
  await expect(page.locator('.receipt-ghost')).toHaveCount(0); await page.keyboard.press('Escape'); await expect(seen).toHaveCount(0); await expect(cell).toBeFocused();
});

test('the command centre shows exactly what the API returned', async ({ page }) => {
  const problems = watch(page); const got = {};
  page.on('response', async (r) => { const key = r.url().split('/api/v1/')[1]; if (['dashboard', 'zones', 'analytics?weeks=4'].includes(key) && r.ok()) got[key] = await r.json().catch(() => got[key]); });
  await signIn(page);
  await expect(page.locator('.city-now[data-live]')).toBeVisible();
  const d = () => got.dashboard; const rupees = (n) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n);
  await expect.poll(() => page.locator('[data-kpi="paid"] .kpi-value').textContent()).toBe(rupees(d().today.payouts));
  await expect.poll(() => page.locator('[data-kpi="ratio"] .kpi-value').textContent()).toBe(`${d().last_28_days.loss_ratio}%`);
  await expect(page.locator('[data-kpi="covered"] .dots i[data-plan]')).toHaveCount(got['analytics?weeks=4'].plans.reduce((n, p) => n + p.workers, 0));
  await expect(page.locator('.flow-step').first()).toContainText(String(got.zones.length));
  expect(problems).toEqual([]);
});

test('the city can be explored by keyboard, and an area opens its details', async ({ page }) => {
  await signIn(page); await expect(page.locator('.city-now[data-live]')).toBeVisible();
  await page.getByRole('group', { name: 'Look at' }).getByRole('button', { name: 'Chennai' }).press('Enter');
  const area = page.locator('.city-now').getByRole('link', { name: /Adyar/ }); await expect(area).toBeVisible();
  await area.press('Enter'); await page.waitForURL('**/heatmap?area=600020'); await expect(page.getByRole('dialog', { name: /Adyar/ })).toBeVisible();
});

test('without WebGL the city is a list of areas, and the page still works', async ({ browser }) => {
  const page = await (await browser.newContext()).newPage(); const errors = []; page.on('pageerror', (e) => errors.push(String(e)));
  await page.addInitScript(() => { HTMLCanvasElement.prototype.getContext = () => null; });
  await signIn(page); await expect(page.locator('.city-now').getByRole('link')).toHaveCount(await page.evaluate(async (api) => (await (await fetch(`${api}/api/v1/zones`, { headers: { Authorization: `Bearer ${JSON.parse(localStorage['gk.staff']).access_token}` } })).json()).length, API)); await expect(page.locator('.city-now').getByRole('link', { name: /Koramangala/ })).toBeVisible();
  expect(errors).toEqual([]);
});

test('the app opens dark, and a choice of light colours is kept', async ({ page }) => {
  await signIn(page); await expect(page.locator('html.dark')).toBeAttached();
  await page.getByRole('button', { name: 'Use light colours' }).click(); await page.reload(); await expect(page.getByText('Workers covered now')).toBeVisible(); await expect(page.locator('html.dark')).toHaveCount(0);
});

test('the money chart changes its period without a new request', async ({ page }) => {
  await signIn(page); const chart = page.locator('[data-kpi="money"]'); await chart.scrollIntoViewIfNeeded();
  await chart.getByRole('button', { name: 'Show table' }).click(); const all = await chart.getByRole('row').count();
  await chart.getByRole('button', { name: '7 days' }).click(); await expect.poll(() => chart.getByRole('row').count()).toBeLessThan(all);
});

test('the city buttons never cover its heading, at any width', async ({ page }) => {
  await signIn(page);
  for (const width of [390, 800, 1040, 1180, 1300, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    const words = await page.locator('.city-words').boundingBox(); const heading = await page.locator('.city-words h2').evaluate((h) => { const r = document.createRange(); r.selectNodeContents(h); return r.getBoundingClientRect().right; });
    const pick = await page.locator('.city-pick').boundingBox();
    expect(pick.x >= heading || pick.y >= words.y + words.height, `at ${width}`).toBe(true);
  }
});

test('on a phone a tap on the money chart shows that day, and the ends of the period can be dragged', async ({ browser }) => {
  const page = await (await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })).newPage(); await signIn(page); await page.goto('/analytics');
  const plot = page.getByRole('slider', { name: 'Week', exact: true }); await plot.scrollIntoViewIfNeeded(); await page.waitForTimeout(900); const box = await plot.boundingBox(); await page.touchscreen.tap(box.x + box.width * 0.4, box.y + 60); const tip = page.locator('.money-tip'); await expect(tip).toBeVisible(); await page.waitForTimeout(500); await expect(tip).toContainText(/Week of .*Premiums₹[\d,]+Payouts₹[\d,]+/); const first = await tip.locator('b').textContent();
  await page.touchscreen.tap(box.x + box.width * 0.9, box.y + 60); await expect(tip.locator('b')).not.toHaveText(first);
  expect(await page.locator('.range-end').first().evaluate((el) => getComputedStyle(el).touchAction)).toBe('none');
});

test('analytics shows the API numbers, zooms, morphs and opens in full without a sideways scrollbar', async ({ page }) => {
  const problems = watch(page); let got;
  page.on('response', async (r) => { if (r.url().includes('analytics?weeks=8') && r.ok()) got = await r.json(); });
  await signIn(page); await page.goto('/analytics');
  const money = page.locator('section', { has: page.getByRole('heading', { name: 'Premiums and payouts by week' }) }); const rupees = (n) => `₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(n)}`; const sum = (list, key) => list.reduce((n, w) => n + w[key], 0);
  await expect.poll(() => got).toBeTruthy(); await expect(money.locator('.money-totals')).toContainText(rupees(sum(got.weeks, 'payouts')));
  const line = money.locator('path[data-line="payouts"]'); const before = await line.getAttribute('d');
  await money.getByRole('button', { name: 'Bars' }).click(); await expect.poll(() => line.getAttribute('d')).not.toBe(before);
  const plot = money.getByRole('slider', { name: 'Week', exact: true }); await plot.scrollIntoViewIfNeeded(); const b = await plot.boundingBox();
  await page.mouse.move(b.x + b.width * 0.62, b.y + 80); await expect(money.locator('.money-tip')).toBeVisible();
  await page.mouse.down(); await page.mouse.move(b.x + b.width - 12, b.y + 90, { steps: 5 }); await page.mouse.up();
  await expect(money.getByRole('button', { name: 'Show all weeks' })).toBeVisible(); await expect(money.locator('.money-totals')).not.toContainText(rupees(sum(got.weeks, 'premiums')));
  await expect(page.locator('.city-glow')).toHaveCount(got.cities.filter((c) => c.paid > 0).length);
  await page.getByRole('button', { name: 'Open Paid by city in full' }).click(); const full = page.getByRole('dialog', { name: 'Paid by city' });
  await expect.poll(async () => { const f = await full.boundingBox(); return [Math.round(f.width), Math.round(f.height)]; }).toEqual([page.viewportSize().width, page.viewportSize().height]);
  await page.keyboard.press('Escape'); await expect(full).toHaveCount(0);
  for (const width of [390, 820, 1360]) { await page.setViewportSize({ width, height: 900 }); await page.waitForTimeout(300); expect(await page.evaluate(() => [...document.querySelectorAll('main *')].filter((e) => e.scrollWidth > e.clientWidth + 1 && ['auto', 'scroll'].includes(getComputedStyle(e).overflowX)).length + Math.max(0, document.documentElement.scrollWidth - innerWidth)), `at ${width}`).toBe(0); }
  expect(problems).toEqual([]);
});

test('every list opens as a board first, with a table one click away', async ({ page }) => {
  const problems = watch(page); await signIn(page);
  for (const path of ['dashboard', 'heatmap', 'workers', 'payouts', 'fraud', 'fraud?tab=blocked', 'settings']) {
    await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith('gk.view.')).forEach((k) => localStorage.removeItem(k))); // each page as on a first visit
    await page.goto(`/${path}`); await expect(page.getByRole('status', { name: 'Loading' })).toHaveCount(0); await expect(page.locator('table')).toHaveCount(0);
    const switches = page.getByRole('button', { name: 'Table', exact: true }); const n = await switches.count(); expect(n, path).toBeGreaterThan(0);
    for (let i = 0; i < n; i += 1) await switches.nth(i).click();
    await expect(page.locator('table').first(), path).toBeVisible(); expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), path).toBeLessThanOrEqual(0);
  }
  expect(problems).toEqual([]);
});

test('the menu folds into a dock, its mark follows the open page, and icons near the pointer grow', async ({ page }) => {
  const problems = watch(page); let api; page.on('response', async (r) => { if (r.url().endsWith('/api/v1/dashboard')) api = await r.json(); });
  await signIn(page); const side = page.locator('.side'); const width = () => side.evaluate((el) => el.offsetWidth); const link = (name) => page.locator('.side').getByRole('link', { name, exact: true });
  const onMark = async (name) => { const [a, b] = await Promise.all([page.locator('.side-now').boundingBox(), link(name).boundingBox()]); return Math.abs(a.y - b.y) + Math.abs(a.height - b.height); };
  for (const [name, path] of [['Settings', 'settings'], ['Payouts', 'payouts'], ['Claims & fraud', 'fraud'], ['Dashboard', 'dashboard']]) { await link(name).click(); await expect(page).toHaveURL(new RegExp(`/${path}$`)); await expect.poll(() => onMark(name)).toBeLessThan(1); }
  await expect.poll(() => api).toBeTruthy(); const todo = api.in_review + api.open_appeals; await expect(link('Claims & fraud').locator('.side-count')).toHaveCount(todo ? 1 : 0); if (todo) await expect(link('Claims & fraud').locator('.side-count')).toContainText(String(todo));
  expect(await width()).toBe(256); await page.getByRole('button', { name: 'Fold the menu' }).click(); await expect.poll(width).toBe(76); await expect.poll(() => onMark('Dashboard')).toBeLessThan(1);
  const size = (name) => link(name).locator('svg').evaluate((el) => el.getBoundingClientRect().width); const box = await link('Payouts').boundingBox(); await page.mouse.move(box.x + 26, box.y + 20);
  await expect.poll(() => size('Payouts')).toBeGreaterThan(27); expect(await size('Settings')).toBeLessThan(21); expect(await size('Analytics')).toBeGreaterThan(21);
  await expect(page.locator('.peek')).toContainText('Money sent and on hold'); await expect(page.locator('.peek')).toContainText('paid today');
  await page.keyboard.press('Escape'); await expect(page.locator('.peek')).toHaveCount(0);
  await link('Heatmap').focus(); await page.keyboard.press('Tab'); await expect(link('Claims & fraud')).toBeFocused(); await expect(page.locator('.peek')).toContainText('Claims to decide on'); // by keyboard too
  await page.setViewportSize({ width: 1280, height: 480 }); await link('Settings').focus(); await expect(link('Settings')).toBeInViewport({ ratio: 1 }); await expect(page.getByRole('button', { name: 'Log out' })).toBeInViewport({ ratio: 1 }); // on a low screen too
  const peek = await page.locator('.peek').boundingBox(); expect(peek.y).toBeGreaterThanOrEqual(0); expect(peek.y + peek.height).toBeLessThanOrEqual(480);
  await page.reload(); await expect(page.getByRole('button', { name: 'Unfold the menu' })).toBeVisible(); expect(await width()).toBe(76); expect(problems).toEqual([]);
});

test('the menu works with less motion, and on a phone it is out of reach until it is opened', async ({ browser }) => {
  const calm = await (await browser.newContext({ viewport: { width: 1280, height: 720 }, reducedMotion: 'reduce' })).newPage(); await signIn(calm);
  await calm.getByRole('button', { name: 'Fold the menu' }).click(); expect(await calm.locator('.side').evaluate((el) => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(el.offsetWidth)))))).toBe(76);
  const box = await calm.locator('.side').getByRole('link', { name: 'Payouts' }).boundingBox(); await calm.mouse.move(box.x + 26, box.y + 20); await calm.waitForTimeout(300); expect(await calm.locator('.side').getByRole('link', { name: 'Payouts' }).locator('svg').evaluate((el) => el.getBoundingClientRect().width)).toBe(20);
  const phone = await (await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })).newPage(); await signIn(phone);
  await expect(phone.locator('.side')).toBeHidden(); await phone.getByRole('button', { name: 'Open menu' }).tap(); await expect(phone.getByRole('button', { name: 'Close menu' })).toBeFocused();
  await expect(phone.locator('.side').getByRole('link', { name: 'Workers' })).toBeInViewport(); await phone.locator('.side').getByRole('link', { name: 'Workers' }).tap(); await expect(phone).toHaveURL(/workers$/); await expect(phone.locator('.side')).toBeHidden(); await expect(phone.locator('.peek')).toBeHidden();
});

test('a trackpad swipe moves every board in every direction, and nobody gets stuck on one', async ({ page }) => {
  await signIn(page); const pause = () => page.waitForTimeout(250); // between two swipes
  for (const path of ['/workers', '/payouts', '/dashboard', '/heatmap', '/fraud?tab=approved', '/']) {
    const home = path === '/'; await page.goto(path); const board = page.locator('.st-board').first(); await board.waitFor();
    if (home) { await page.locator('.story[data-ready]').waitFor(); await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' })); } else await board.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'instant' }));
    await page.waitForTimeout(500); const box = await board.boundingBox(); const over = [box.x + box.width / 2, Math.min(700, box.y + box.height / 2)]; await page.mouse.move(...over);
    const spot = () => board.locator('.st-spot').first().evaluate((el) => { const t = new DOMMatrix(getComputedStyle(el).transform); return [t.m41, t.m42]; }); const top = () => page.evaluate(() => window.scrollY); const url = page.url(); const y0 = await top();
    const swipe = async (x, y) => { const a = await spot(); for (let i = 0; i < 4; i++) await page.mouse.wheel(x, y); const about = (by, off) => { expect(off, path).toBeGreaterThan(by - 12); expect(off, path).toBeLessThan(by + 12); };
      await expect(async () => { const b = await spot(); about(-4 * x, b[0] - a[0]); about(-4 * y, b[1] - a[1]); }).toPass({ timeout: home ? 400 : 3000, intervals: [30] }); expect(await top(), path).toBe(y0); await pause(); };
    await swipe(20, 0); await swipe(-20, 0); await swipe(0, 20); await swipe(0, -20); await swipe(15, 15); await swipe(-15, -15); expect(page.url()).toBe(url);
    if (home) { await page.mouse.wheel(0, -200); await expect.poll(top).toBeLessThan(y0); } // back at the start, up returns to the story
    else { // a scroll that began on the page goes on when a board comes under the pointer
      const before = await spot(); await page.mouse.move(box.x + 40, 30); await page.mouse.wheel(0, -30); await page.mouse.move(...over); await page.mouse.wheel(0, -30); await expect.poll(async () => y0 - (await top())).toBeGreaterThan(50); expect(Math.abs((await spot())[1] - before[1])).toBeLessThan(1);
    }
  }
});

test('cards keep their own background, edge and light in both looks', async ({ page }) => {
  await signIn(page); await page.goto('/payouts'); const card = page.locator('.card').first(); await expect(card).toBeVisible();
  for (const dark of [true, false]) { await page.evaluate((on) => document.documentElement.classList.toggle('dark', on), dark); expect(await card.evaluate((el) => getComputedStyle(el).backgroundImage), dark ? 'dark' : 'light').toMatch(/radial-gradient.*gradient/); }
});

test('the cursor takes the shape of what is under it, and a click still lands exactly there', async ({ page }) => {
  const problems = watch(page); await signIn(page); const halo = page.locator('.cur-halo'); const tag = page.locator('.cur-tag'); const cur = (target) => target.evaluate((el) => getComputedStyle(el).cursor);
  const over = async (target, mode, label, at) => { await target.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'instant' })); await target.hover({ position: at }); await expect(halo).toHaveAttribute('data-mode', mode); if (label) await expect(tag).toHaveText(label); };
  await page.goto('/payouts'); await expect(page.locator('.matrix button').first()).toBeVisible();
  await over(page.locator('.matrix button').nth(3), 'frame', 'Inspect'); await over(page.locator('.people .person').first(), 'drag', 'View'); await over(page.locator('.st-board'), 'drag', 'Drag', { x: 28, y: 270 });
  const next = page.getByRole('button', { name: 'Next', exact: true }); await over(next, 'wrap'); // the halo takes the button's own shape, and the button leans towards the pointer
  await expect.poll(async () => { const [a, b] = await Promise.all([halo.boundingBox(), next.boundingBox()]); return Math.abs(a.width - b.width - 8) + Math.abs(a.x - b.x + 4); }).toBeLessThan(2);
  const box = await next.boundingBox(); await page.mouse.move(box.x + box.width - 3, box.y + box.height - 3); await expect.poll(() => next.evaluate((el) => parseFloat(el.style.translate))).toBeGreaterThan(2); await page.mouse.down(); await page.mouse.up(); await expect(page).toHaveURL(/page=2/);
  await over(page.getByLabel('Search payouts'), 'off'); expect(await cur(page.getByLabel('Search payouts'))).toBe('text'); await expect.poll(() => next.evaluate((el) => el.style.translate)).toBe(''); // and it goes back
  const words = page.getByText('A payout is saved before it is sent'); await words.evaluate((el) => el.scrollIntoView({ block: 'center', behavior: 'instant' })); await words.hover({ position: { x: 40, y: 10 } }); await expect.poll(() => cur(words)).toBe('text');
  await page.getByRole('button', { name: 'Table', exact: true }).click(); await over(page.locator('.pay-row').nth(2), 'frame', null, { x: 420, y: 20 }); expect(await cur(next)).toMatch(/svg.*pointer$/);
  await page.goto('/heatmap'); await over(page.locator('.leaflet-container'), 'aim', 'Explore', { x: 300, y: 200 }); await page.goto('/analytics'); await over(page.locator('.money-plot'), 'point');
  const seen = async () => page.evaluate(() => document.querySelector('.cur').matches(':popover-open')); expect(await seen()).toBe(true);
  await page.getByRole('button', { name: /Open Premiums and payouts by week in full/ }).click(); await over(page.locator('.money-plot'), 'point'); await page.keyboard.press('Escape');
  await page.keyboard.press('Tab'); await expect(page.locator('.cur')).not.toHaveClass(/is-on/); expect(problems).toEqual([]); // by keyboard the focus ring shows the way
});

test('with less motion or on a touch screen the normal cursor stays', async ({ browser }) => {
  for (const kind of [{ reducedMotion: 'reduce' }, { hasTouch: true, isMobile: true }, { forcedColors: 'active' }]) {
    const page = await (await browser.newContext({ viewport: { width: 1000, height: 700 }, ...kind })).newPage(); await signIn(page); await page.mouse.move(300, 300); await page.mouse.move(320, 320); await page.waitForTimeout(200);
    await expect(page.locator('.cur')).toHaveCount(0); expect(await page.locator('html').getAttribute('class')).not.toContain('gk-cursor'); await page.context().close();
  }
});

test('a page whose file cannot be loaded says so, and the rest of the site still works', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  await page.route(/\/assets\/Payouts-.*\.js/, (route) => route.abort());
  await page.goto('/login');
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await expect(page.getByText('Workers covered now')).toBeVisible();
  await page.getByRole('link', { name: 'Payouts', exact: true }).click();
  await expect(page.getByText("This page couldn't be loaded")).toBeVisible();
  await page.getByRole('link', { name: 'Workers', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Workers' })).toBeVisible();
});

test('pages still open when the connection hangs after the first one', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  await page.goto('/login');
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await expect(page.getByText('Workers covered now')).toBeVisible();
  await page.waitForTimeout(6000); // the other pages are fetched quietly in this time
  await page.route('**/assets/**', () => {}); // from here on, no file ever arrives
  for (const name of ['Payouts', 'Workers', 'Heatmap', 'Analytics', 'Claims & fraud', 'Settings', 'Chat simulator', 'Demo console']) {
    await page.getByRole('link', { name, exact: true }).click();
    await expect(page.getByRole('heading', { level: 1, name })).toBeVisible({ timeout: 5000 });
  }
});

test('the recorded run opens even when its first download hangs, and says it is opening', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  let tries = 0;
  await page.route('**/recorded.json', (route) => { tries += 1; if (tries > 1) route.continue(); });
  await page.goto('/login');
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await expect(page.getByRole('button', { name: 'Opening the recording' })).toBeDisabled();
  await expect(page.getByText('Recorded run from')).toBeVisible({ timeout: 25000 });
  expect(tries).toBe(2);
});

test('when the recording never arrives, the sign-in page says so and it can be tried again', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  await page.route('**/recorded.json', () => {});
  await page.goto('/login');
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await expect(page.getByRole('alert')).toContainText('The recording could not be loaded', { timeout: 40000 });
  await expect(page.getByRole('button', { name: 'Watch the recorded run' })).toBeEnabled();
});

test('a page whose file takes very long says so and offers to load it again', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort());
  await page.route(/\/assets\/Payouts-.*\.js/, () => {});
  await page.goto('/login');
  await page.getByRole('button', { name: 'Watch the recorded run' }).click();
  await page.getByRole('link', { name: 'Payouts', exact: true }).click();
  await expect(page.getByText('This is taking longer than usual')).toBeVisible();
  await page.unroute(/\/assets\/Payouts-.*\.js/);
  await page.getByRole('button', { name: 'Load it again' }).click();
  await expect(page.getByText('This is taking longer than usual')).toHaveCount(0);
});

for (const [name, viewport] of [['a computer', { width: 1360, height: 850 }], ['a phone', { width: 390, height: 844 }]]) {
  test(`the tour lights up a real part of every page, on ${name} with a slow connection`, async ({ browser }) => {
    test.slow();
    const page = await (await browser.newContext({ viewport, storageState: undefined })).newPage(); const errors = []; page.on('pageerror', (e) => errors.push(String(e)));
    await page.route('**/api/**', (route) => route.abort()); await page.goto('/login'); await page.evaluate(() => localStorage.clear()); await page.getByRole('button', { name: 'Watch the recorded run' }).click();
    await page.getByRole('button', { name: 'Start the tour' }).waitFor();
    const net = await page.context().newCDPSession(page); await net.send('Network.enable'); await net.send('Network.setCacheDisabled', { cacheDisabled: true });
    await net.send('Network.emulateNetworkConditions', { offline: false, latency: 500, downloadThroughput: 90000, uploadThroughput: 90000 }); // pages arrive in pieces, and lists grow after they are lit
    await page.getByRole('button', { name: 'Start the tour' }).click(); const card = page.getByRole('dialog');
    for (let i = 1; i <= 10; i += 1) {
      await expect(card).toContainText(`${i} of 10`);
      if (i > 1 && i < 10) await expect(page.locator('.tour-light[data-lit="true"]')).toBeVisible();
      await page.waitForTimeout(1500); const [c, l] = [await card.boundingBox(), await page.locator('.tour-light').boundingBox()];
      expect(c.x >= 0 && c.y >= 0 && c.x + c.width <= viewport.width && c.y + c.height <= viewport.height, `card ${i} is inside the screen`).toBe(true);
      if (i > 1 && i < 10) { // most of the lit part is on the screen, and the card doesn't hide most of what is
        const seen = Math.min(l.y + l.height, viewport.height) - Math.max(l.y, 0); expect(seen, `part ${i} is on the screen`).toBeGreaterThan(Math.min(l.height, viewport.height) * (l.height > viewport.height ? 0.8 : 0.45));
        const over = Math.max(0, Math.min(l.y + l.height, c.y + c.height) - Math.max(l.y, c.y)) * Math.max(0, Math.min(l.x + l.width, c.x + c.width) - Math.max(l.x, c.x)); expect(over / (l.width * seen), `card ${i} leaves its part readable`).toBeLessThan(0.55);
      }
      await shot(page, `tour-${viewport.width}-${i}`, false);
      await card.getByRole('button', { name: i === 10 ? 'Finish' : 'Next' }).click();
    }
    await expect(card).toHaveCount(0); await net.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }); await page.reload(); expect(errors).toEqual([]);
    expect(await page.evaluate(() => localStorage.getItem('gk.tour'))).toBe('seen');
  });
}
