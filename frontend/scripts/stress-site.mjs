/**
 * Stress test for the website, against the running stack. It only reads, so no data changes.
 * Usage: node scripts/stress-site.mjs   (SITE=http://localhost:8080)
 */
import { readFileSync } from 'node:fs';
import { chromium } from '@playwright/test';

const SITE = process.env.SITE || 'http://localhost:8080';
const PASSWORD = process.env.DEMO_PASSWORD || readFileSync(new URL('../../.env', import.meta.url), 'utf8').match(/^DEMO_PASSWORD=(.*)$/m)[1];
const checks = [];
const check = (name, ok, detail) => { checks.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name.padEnd(46)} ${detail}`); };
const at = (list, q) => [...list].sort((a, b) => a - b)[Math.min(list.length - 1, Math.floor(list.length * q))];
const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-gpu', '--ignore-gpu-blocklist', ...(process.platform === 'darwin' ? ['--use-angle=metal'] : [])] });

/** Scrolls the whole story up and down while the pointer moves, timing every frame. */
async function ride(name, options, slowdown, goal) {
  const page = await (await browser.newContext(options)).newPage(); const errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  await page.addInitScript(() => { window.__story = null; });
  const cdp = await page.context().newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate: slowdown });
  await page.goto(SITE); await page.waitForSelector('.story[data-ready]'); await page.waitForTimeout(500);
  const r = await page.evaluate(() => new Promise((done) => {
    const frames = []; const long = []; new PerformanceObserver((l) => long.push(...l.getEntries().map((e) => e.duration))).observe({ type: 'longtask' });
    const tall = document.documentElement.scrollHeight - innerHeight; const began = performance.now(); let last = began; const run = 14000;
    const step = (now) => {
      frames.push(now - last); last = now; const t = (now - began) / run;
      if (t >= 1) { done({ frames: frames.slice(1), long, scene: window.__story?.stats() }); return; }
      scrollTo(0, tall * (t < 0.7 ? t / 0.7 : 1 - (t - 0.7) / 0.3));
      dispatchEvent(new PointerEvent('pointermove', { clientX: innerWidth * (0.5 + 0.4 * Math.sin(now / 300)), clientY: innerHeight * (0.5 + 0.4 * Math.cos(now / 410)) }));
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }));
  const typical = at(r.frames, 0.5); const slow = at(r.frames, 0.95);
  check(`${name}: smooth from top to bottom and back`, 1000 / typical >= goal, `${(1000 / typical).toFixed(0)} frames a second, 95% of frames within ${slow.toFixed(0)} ms, longest pause ${Math.max(0, ...r.long).toFixed(0)} ms, ${r.scene?.count} drops`);
  check(`${name}: no errors`, !errors.length, errors[0] || '');
  await page.context().close();
}
await ride('Laptop', { viewport: { width: 1440, height: 820 } }, 1, 55);
await ride('Slow laptop, 4 times slower', { viewport: { width: 1366, height: 700 } }, 4, 40);
await ride('Phone, 4 times slower', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, 4, 40);

/** The pages after sign-in: move between all of them, scrolling and pointing, while the drops rearrange. */
async function work(name, options, slowdown, goal) {
  const page = await (await browser.newContext(options)).newPage(); const errors = [];
  page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  await page.goto(`${SITE}/login`); await page.getByLabel('Email address').fill('demo@gigkavach.local'); await page.getByLabel('Password').fill(PASSWORD); await page.getByRole('button', { name: 'Sign in' }).click();
  await page.waitForSelector('.sky[data-live]');
  const cdp = await page.context().newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate: slowdown });
  const r = await page.evaluate(async () => {
    const frames = []; let last = performance.now(); let on = true;
    const step = (now) => { frames.push(now - last); last = now; dispatchEvent(new PointerEvent('pointermove', { clientX: innerWidth * (0.5 + 0.4 * Math.sin(now / 300)), clientY: 160 })); if (on) requestAnimationFrame(step); }; requestAnimationFrame(step);
    const wait = (ms) => new Promise((done) => { setTimeout(done, ms); });
    for (const link of document.querySelectorAll('aside nav a')) { link.click(); await wait(900); for (let y = 0; y < 5; y += 1) { scrollTo(0, y * 130); await wait(60); } scrollTo(0, 0); }
    on = false; return { frames: frames.slice(1) };
  });
  const typical = at(r.frames, 0.5);
  check(`${name}: all nine pages after sign-in`, 1000 / typical >= goal && !errors.length, `${(1000 / typical).toFixed(0)} frames a second, 95% of frames within ${at(r.frames, 0.95).toFixed(0)} ms${errors[0] ? `, ${errors[0]}` : ''}`);
  await page.context().close();
}
await work('Laptop', { viewport: { width: 1440, height: 820 } }, 1, 55);
await work('Slow laptop, 4 times slower', { viewport: { width: 1366, height: 700 } }, 4, 40);

/** Coming and going must give memory and graphics contexts back. */
const page = await (await browser.newContext()).newPage(); const warnings = []; page.on('console', (m) => /context/i.test(m.text()) && warnings.push(m.text()));
const cdp = await page.context().newCDPSession(page); await cdp.send('HeapProfiler.enable');
const heap = async () => { await cdp.send('HeapProfiler.collectGarbage'); return (await cdp.send('Runtime.getHeapUsage')).usedSize / 1e6; };
const visit = async () => { await page.waitForSelector('.story[data-ready]'); await page.locator('.st-top a').first().click(); await page.waitForURL('**/login'); await page.goBack(); };
await page.goto(SITE); for (let i = 0; i < 4; i += 1) await visit();
const first = await heap(); for (let i = 0; i < 20; i += 1) await visit(); const after = await heap();
check('20 more visits: memory given back', after - first < 5 && !warnings.length, `${first.toFixed(1)} MB, then ${after.toFixed(1)} MB${warnings[0] ? `, ${warnings[0]}` : ''}`);
await browser.close();

/** A crowd: everyone loads the page and all its parts at the same moment. */
const html = await (await fetch(SITE)).text(); const parts = [...html.matchAll(/(?:src|href)="(\/[^"]+\.(?:js|css|woff2))"/g)].map((m) => m[1]);
const people = 300; const times = []; let failed = 0; let next = 0;
const began = performance.now();
await Promise.all(Array.from({ length: 100 }, async () => {
  while (next < people) { next += 1; const t = performance.now(); const all = await Promise.all(['/', ...parts].map((p) => fetch(SITE + p).then(async (r) => { await r.arrayBuffer(); return r.ok; }).catch(() => false))); failed += all.filter((ok) => !ok).length; times.push(performance.now() - t); }
}));
check(`${people} people, 100 at once, load the page`, !failed && at(times, 0.95) < 2000, `95% within ${at(times, 0.95).toFixed(0)} ms, ${(people / (performance.now() - began) * 1000).toFixed(0)} pages a second, ${failed} failed`);
process.exit(checks.every(Boolean) ? 0 : 1);
