// Films the app for the README video, one short clip per page, into the folder given. Needs a running copy with demo data that may be changed:
// KEEP=1 ../scripts/test-buttons.sh, then: SITE=http://localhost:8090 node scripts/film.mjs <folder> [clip names]
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { chromium } from '@playwright/test';

const [out, ...only] = process.argv.slice(2);
const SITE = process.env.SITE;
if (!out || !SITE || /:8080\b/.test(SITE)) throw new Error('Give a folder, and SITE for a copy. Filming starts storms, so never use your own system on port 8080.');
const { ADMIN_PASSWORD } = Object.fromEntries(readFileSync('../.env', 'utf8').split('\n').map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]));
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--ignore-gpu-blocklist', ...(process.platform === 'darwin' ? ['--use-angle=metal'] : [])] });
const context = await browser.newContext({ viewport: { width: 1360, height: 850 }, deviceScaleFactor: 1.5 });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** Saves every frame Chrome draws, with its time, as a list ffmpeg can join. */
async function film(page, name, act) {
  if (only.length && !only.includes(name)) return;
  const dir = `${out}/${name}`; rmSync(dir, { recursive: true, force: true }); mkdirSync(dir, { recursive: true });
  const cdp = await context.newCDPSession(page); const frames = [];
  cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => { const file = `${String(frames.length).padStart(5, '0')}.jpg`; writeFileSync(`${dir}/${file}`, Buffer.from(data, 'base64')); frames.push([file, metadata.timestamp]); cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {}); });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 2040, maxHeight: 1275 });
  const began = Date.now() / 1000; await act(); const ended = Date.now() / 1000;
  await cdp.send('Page.stopScreencast'); await cdp.detach();
  const lines = frames.flatMap(([file, at], i) => [`file '${file}'`, `duration ${Math.max(0.001, (frames[i + 1]?.[1] ?? ended) - at).toFixed(4)}`]);
  writeFileSync(`${dir}/list.txt`, [...lines, `file '${frames.at(-1)[0]}'`].join('\n'));
  console.log(name, (ended - began).toFixed(1), 's', frames.length, 'frames');
}
/** Moves the pointer like a hand would. */
let hand = [680, 600];
async function move(page, to, ms = 700) {
  const box = Array.isArray(to) ? null : await to.boundingBox(); const goal = box ? [box.x + box.width / 2, box.y + box.height / 2] : to; const from = hand; const t0 = Date.now();
  for (let t = 0; t < 1;) { t = Math.min(1, (Date.now() - t0) / ms); const e = t * t * (3 - 2 * t); await page.mouse.move(from[0] + (goal[0] - from[0]) * e, from[1] + (goal[1] - from[1]) * e); await wait(12); }
  hand = goal;
}
const press = async (page, to, ms) => { await move(page, to, ms); await wait(150); await page.mouse.down(); await wait(60); await page.mouse.up(); };
const scroll = (page, by, ms) => page.evaluate(([d, t]) => new Promise((done) => { const y = scrollY; const s = performance.now(); const go = (n) => { const p = Math.min(1, (n - s) / t); scrollTo(0, y + d * p * p * (3 - 2 * p)); if (p < 1) requestAnimationFrame(go); else done(); }; requestAnimationFrame(go); }), [by, ms]);

const page = await context.newPage();
await page.goto(SITE); await page.waitForSelector('.story[data-ready]'); await wait(1500);
await film(page, 'story', async () => { await wait(700); await scroll(page, 850 * 3.2, 6500); await wait(500); });

await page.goto(`${SITE}/login`);
await page.getByLabel('Email address').fill('admin@gigkavach.local'); await page.getByLabel('Password').fill(ADMIN_PASSWORD);
await page.getByRole('button', { name: 'Sign in' }).click(); await page.getByText('Workers covered now').waitFor();
await page.getByRole('button', { name: 'Fold the menu' }).click(); await wait(3000);
await film(page, 'dashboard', async () => { await wait(500); const c = await page.locator('.city-now').boundingBox(); await move(page, [c.x + c.width * 0.3, c.y + c.height * 0.6], 900); await press(page, page.locator('.city-pick').getByRole('button', { name: 'Mumbai' }), 1100); await wait(500); await move(page, [c.x + c.width * 0.5, c.y + c.height * 0.55], 900); await wait(1500); });

// One rider joins, then the storm that pays them is filmed from the console and from their chat.
await page.goto(`${SITE}/simulator`); await page.getByRole('button', { name: 'New worker' }).click(); await page.getByRole('button', { name: 'Sign up in one click' }).click(); await page.getByText('Signed up. Cover starts').waitFor();
await page.getByRole('button', { name: 'Skip the wait' }).click(); await page.getByText('Cover has started.').waitFor();
const rider = (await page.getByText('Chat simulator, as').textContent()).replace(/\D/g, '').slice(-4);
await page.goto(`${SITE}/demo`); await wait(3000);
await film(page, 'storm', async () => { await wait(300); await press(page, page.getByRole('button', { name: 'Start', exact: true }), 800); await page.getByText('Finished', { exact: true }).waitFor({ timeout: 40000 }); await move(page, [820, 420], 500); await wait(1700); });

await page.goto(`${SITE}/simulator`); await page.getByRole('button', { name: new RegExp(`Worker ${rider}`) }).click(); await wait(2500);
await page.evaluate(() => scrollTo(0, 260)); await wait(500);
const token = await page.evaluate(() => JSON.parse(localStorage['gk.staff']).access_token);
await film(page, 'chat', async () => {
  const seen = await page.getByAltText(/^payout card/).count();
  await fetch(`${SITE}/api/v1/demo/storm`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ pincode: '560034', kind: 'storm', hours: 2 }) });
  for (let i = 0; i < 100 && (await page.getByAltText(/^payout card/).count()) === seen; i += 1) await wait(200);
  await wait(3000);
});

await page.goto(`${SITE}/fraud`); await wait(3500);
await film(page, 'fraud', async () => { await wait(400); await scroll(page, 330, 1100); await press(page, page.getByRole('tab', { name: /^Blocked/ }).or(page.getByRole('button', { name: /^Blocked/ })).first(), 800); await wait(700); await move(page, [700, 330], 900); await wait(2800); });

await page.goto(`${SITE}/payouts`); await wait(3500);
const cell = page.getByRole('group', { name: 'Latest payouts, newest first' }).getByRole('button').nth(4); await cell.evaluate((el) => scrollTo(0, el.getBoundingClientRect().top - 420));
await film(page, 'payout', async () => { await wait(400); await press(page, cell, 1000); await page.getByRole('list', { name: 'Status changes' }).waitFor(); await wait(3600); });
await browser.close();
