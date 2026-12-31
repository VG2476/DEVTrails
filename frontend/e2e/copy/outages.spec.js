import { execFileSync } from 'node:child_process';
import { expect, test } from '@playwright/test';
import { api, one, session, SITE, storm, until } from './lib.js';

// What people see on the website while a part of the system is off, and that it all comes back without a reload.
// Only for scripts/test-system.sh, which starts the whole copy with its standby database.
const docker = (...args) => execFileSync('docker', args, { encoding: 'utf8' });
const box = (name) => `gkcopy-${name}-1`;
const off = (...names) => docker('stop', '-t', '2', ...names.map(box));
async function on(...names) {
  docker('start', ...names.map(box)); await until(() => names.every((n) => /healthy|^$/.test(docker('inspect', '-f', '{{if .State.Health}}{{.State.Health.Status}}{{end}}', box(n)).trim()) && !/unhealthy/.test(docker('inspect', '-f', '{{if .State.Health}}{{.State.Health.Status}}{{end}}', box(n)))), 'the parts to start', 90000);
  await until(async () => (await fetch(`${SITE}/api/v1/health`).then((r) => r.json()).catch(() => ({}))).status === 'ok', 'the system to be healthy', 90000);
}
async function open(page, path) {
  const s = JSON.stringify(await session()); await page.addInitScript((v) => { if (!localStorage.getItem('gk.staff')) localStorage.setItem('gk.staff', v); }, s);
  await page.goto(SITE + path); await expect(page.locator('.sky-title h1')).toBeVisible();
}
const banner = (page) => page.getByText('You are seeing the standby copy, and changes are paused.');
const paid = () => one("SELECT COUNT(*) FROM payouts");
test.setTimeout(240000);

test('Redis off: the page says it refreshes by itself, new payouts still appear, and it goes live again', async ({ page }) => {
  await open(page, '/payouts'); await expect(page.getByText('Live', { exact: true })).toBeVisible({ timeout: 40000 });
  await page.evaluate(() => { window.sameVisit = true; }); off('redis');
  try {
    await expect(page.getByText('Refreshing every 15 s')).toBeVisible({ timeout: 40000 }); const before = paid(); await storm('110085', 'storm').catch(() => storm('110001', 'storm')); const now = paid(); expect(Number(now)).toBeGreaterThan(Number(before));
    await expect.poll(async () => (await page.locator('main').textContent()).replaceAll(',', '').includes(now), { timeout: 40000 }).toBe(true);
  } finally { await on('redis'); }
  await expect(page.getByText('Live', { exact: true })).toBeVisible({ timeout: 60000 }); expect(await page.evaluate(() => window.sameVisit)).toBe(true);
});

test('main database off: a notice, real pages, and a change is refused with a reason', async ({ page }) => {
  await open(page, '/settings'); const box1 = page.locator('form input[type=number]').first(); await expect(box1).toBeVisible(); const saved = one("SELECT GROUP_CONCAT(weekly_price ORDER BY code) FROM plans"); off('mysql');
  try {
    await expect(banner(page)).toBeVisible({ timeout: 90000 }); await page.getByRole('button', { name: /^Save/ }).first().click(); await expect(page.getByText(/nothing can be changed right now/)).toBeVisible({ timeout: 30000 });
    for (const [link, path] of [['Workers', '/workers'], ['Payouts', '/payouts']]) { await page.getByRole('link', { name: link, exact: true }).first().click(); await expect(page).toHaveURL(new RegExp(path)); await expect(page.locator('main :text("₹"):visible, main :text("Bengaluru"):visible').first()).toBeVisible({ timeout: 40000 }); }
  } finally { await on('mysql'); }
  await expect(banner(page)).toHaveCount(0, { timeout: 60000 }); expect(one("SELECT GROUP_CONCAT(weekly_price ORDER BY code) FROM plans")).toBe(saved);
});

test('both databases off for longer than a login lasts: nobody is logged out', async ({ page }) => {
  await open(page, '/dashboard'); const shown = await page.locator('.sky-value').textContent(); off('mysql', 'mysql-standby');
  try {
    await page.evaluate(() => { const s = JSON.parse(localStorage.getItem('gk.staff')); localStorage.setItem('gk.staff', JSON.stringify({ ...s, access_token: 'expired' })); });
    await page.waitForTimeout(40000); await expect(page).toHaveURL(/dashboard/); expect(await page.locator('.sky-value').textContent()).toBe(shown);
  } finally { await on('mysql', 'mysql-standby'); }
  await page.goto(`${SITE}/workers`); await expect(page.locator('.sky-title h1')).toBeVisible({ timeout: 40000 }); await expect(page).toHaveURL(/workers/);
});

test('every API process off: what was on the screen stays, the front page opens, and work goes on afterwards', async ({ page, context }) => {
  await open(page, '/dashboard'); const shown = await page.locator('.sky-value').textContent(); off('api-1', 'api-2');
  try {
    await page.waitForTimeout(20000); expect(await page.locator('.sky-value').textContent()).toBe(shown); const other = await context.newPage(); await other.goto(`${SITE}/`); await expect(other.locator('.story')).toBeVisible(); await other.close();
  } finally { await on('api-1', 'api-2'); }
  await page.getByRole('link', { name: 'Workers', exact: true }).first().click(); await expect(page.locator('main :text("Bengaluru"):visible').first()).toBeVisible({ timeout: 40000 }); expect((await api('GET', '/dashboard')).status).toBe(200);
});

test('both workers off: the System page and the bell say so, and the warning goes away by itself', async ({ page }) => {
  await open(page, '/system'); await expect(page.getByText('Payouts sent by hour')).toBeVisible(); const alarm = page.getByText('No worker is running, so claims, payouts and messages are waiting.');
  await expect(alarm).toHaveCount(0, { timeout: 60000 }); off('worker-1', 'worker-2');
  try {
    await expect(alarm.first()).toBeVisible({ timeout: 80000 }); await page.reload(); await page.getByRole('button', { name: 'Notifications, new' }).click(); await expect(page.getByRole('button', { name: /No worker is running/ })).toBeVisible();
    await page.keyboard.press('Escape'); await page.mouse.click(5, 5);
  } finally { await on('worker-1', 'worker-2'); }
  await page.goto(`${SITE}/system`); await expect(page.locator('main')).toContainText(/Everything is working|Needs attention/); await expect(page.locator('main').getByText(/No worker is running/)).toHaveCount(0, { timeout: 60000 });
});
