import { expect, test } from '@playwright/test';
import { api, join, one, session, SITE, sql, storm, until } from './lib.js';

// Every button that changes something: press it on the page, then ask the database whether it really happened.
// They run one after another (one worker), because they share one database; the reset comes last.
const rupees = (text) => Number(text.replace(/[^\d.]/g, ''));
let problems = [];
async function open(page, path, who = 'admin') {
  const s = JSON.stringify(await session(who)); problems = [];
  page.on('console', (m) => m.type() === 'error' && !/tile|ERR_FAILED/.test(m.text() + m.location().url) && problems.push(m.text())); page.on('pageerror', (e) => problems.push(String(e))); page.on('response', (r) => r.url().includes('/api/') && r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  await page.addInitScript((v) => { if (!localStorage.getItem('gk.staff')) localStorage.setItem('gk.staff', v); }, s); await page.goto(SITE + path); await expect(page.locator('.sky-title h1')).toBeVisible();
}
const toast = (page, text) => expect(page.locator('[aria-live=polite]').getByText(text)).toBeVisible();
const figure = async (page) => rupees(await page.locator('.sky-value').textContent());
const card = (page, name) => page.locator('section.card').filter({ has: page.getByRole('heading', { name, exact: true }) });
test.afterEach(() => { if (test.info().status === 'passed') expect(problems).toEqual([]); });

test.describe('demo console', () => {
  for (const [i, [pincode, kind, hours, name]] of [['560102', 'storm', '1', 'HSR Layout'], ['110001', 'heatwave', '2', 'Connaught Place'], ['400001', 'smog', '3', 'Fort'], ['600020', 'curfew', '4', 'Adyar']].entries()) {
    test(`${kind} in ${name}: every number on the screen is in the database, and every link opens the right page`, async ({ page }) => {
      await open(page, '/demo'); await page.getByLabel('Area').selectOption(pincode); await page.getByLabel('Type').selectOption(kind); await page.getByLabel('Length').selectOption(hours);
      const before = one('SELECT COUNT(*) FROM demo_runs'); await page.getByRole('button', { name: 'Start', exact: true }).click(); await expect(page.getByText('Finished', { exact: true })).toBeVisible({ timeout: 45000 });
      expect(Number(one('SELECT COUNT(*) FROM demo_runs'))).toBe(Number(before) + 1); const [event, k, long] = sql('SELECT event_id,kind,TIMESTAMPDIFF(HOUR,starts_at,ends_at) FROM demo_runs ORDER BY created_at DESC LIMIT 1')[0]; expect([k, long]).toEqual([kind, hours]);
      const fact = async (label) => (await page.locator('dl > div').filter({ has: page.locator('dt', { hasText: new RegExp(`^${label}$`) }) }).locator('dd').textContent()).trim();
      const [claims, review, blocked, payouts, paid, sum] = sql(`SELECT COUNT(DISTINCT c.id),COUNT(DISTINCT IF(c.status='review',c.id,NULL)),COUNT(DISTINCT IF(c.status='blocked',c.id,NULL)),COUNT(p.id),SUM(p.status='paid'),SUM(IF(p.status='paid',p.amount,0)) FROM claims c LEFT JOIN payouts p ON p.claim_id=c.id WHERE c.event_id=${event}`)[0];
      expect(Number(claims)).toBeGreaterThan(0); expect(await fact('Claims')).toBe(claims); expect(await fact('Sent to review')).toBe(review); expect(await fact('Blocked')).toBe(blocked); expect(await fact('Payouts paid')).toBe(`${paid} of ${payouts}`); expect(rupees(await fact('Amount paid'))).toBeCloseTo(Number(sum), 1);
      await page.getByRole('link', { name: ['See the payouts', 'See the claims', 'See the area', 'See the area'][i] }).click(); await expect(page).toHaveURL([/\/payouts$/, /\/fraud$/, /area=400001/, /area=600020/][i]); if (i > 1) await expect(page.getByRole('dialog', { name: new RegExp(name) })).toBeVisible();
    });
  }
  test('a run ends even when a payout keeps failing, and says so', async ({ page }) => {
    const w = await join({ upi: 'broken@fail', pincode: '560038' }); await open(page, '/demo'); await page.getByLabel('Area').selectOption('560038'); await page.getByRole('button', { name: 'Start', exact: true }).click();
    await until(() => one(`SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.worker_id='${w.id}' AND p.status='retrying'`) === '1', 'the payout to fail');
    await expect(page.getByText('Finished', { exact: true })).toBeVisible({ timeout: 30000 }); await expect(page.getByText(/1 payout didn’t go through/)).toBeVisible();
  });
  test('a run where nobody is covered ends too, and says why nothing was paid', async ({ page }) => {
    const [area] = sql("SELECT z.pincode FROM zones z LEFT JOIN worker_pincodes w ON w.pincode=z.pincode GROUP BY 1 ORDER BY COUNT(w.worker_id) LIMIT 1")[0]; const ids = sql(`SELECT DISTINCT worker_id FROM worker_pincodes WHERE pincode='${area}'`).map((r) => `'${r[0]}'`).join() || "''";
    const kept = sql(`SELECT id FROM policies WHERE status='active' AND worker_id IN (${ids})`).map((r) => `'${r[0]}'`).join() || "''"; sql(`UPDATE policies SET covers_from=covers_from+INTERVAL 300 DAY,covers_until=covers_until+INTERVAL 300 DAY WHERE id IN (${kept})`);
    try { await open(page, '/demo'); await page.getByLabel('Area').selectOption(area); await page.getByRole('button', { name: 'Start', exact: true }).click(); await expect(page.getByText('Finished', { exact: true })).toBeVisible({ timeout: 30000 }); await expect(page.getByText(/Nobody .* covered/)).toBeVisible(); }
    finally { sql(`UPDATE policies SET covers_from=covers_from-INTERVAL 300 DAY,covers_until=covers_until-INTERVAL 300 DAY WHERE id IN (${kept})`); }
  });
});

test.describe('claims and fraud', () => {
  test.beforeAll(async () => { // enough claims to decide on, made the normal way
    test.setTimeout(150000); const few = () => Number(one("SELECT COUNT(*) FROM claims WHERE status='review'")) < 5 || Number(one("SELECT COUNT(*) FROM claims c LEFT JOIN appeals a ON a.claim_id=c.id WHERE c.status='blocked' AND a.id IS NULL AND c.assessed_at>UTC_TIMESTAMP()-INTERVAL 40 HOUR")) < 3;
    for (const [pin, kind] of [['560102', 'storm'], ['560034', 'smog'], ['600020', 'storm'], ['110001', 'curfew'], ['400001', 'storm']]) if (few()) await storm(pin, kind, 2);
  });
  const waiting = () => sql("SELECT id,amount FROM claims WHERE status='review' ORDER BY created_at DESC,id");
  test('“Pay the rest” pays the other half, and every counter follows without a reload', async ({ page }) => {
    await open(page, '/fraud'); const [id, amount] = waiting()[0]; const count = waiting().length; expect(await figure(page)).toBe(count); const sent = Number(one(`SELECT COALESCE(SUM(amount),0) FROM payouts WHERE claim_id='${id}'`)); expect(sent).toBeCloseTo(Number(amount) / 2, 0);
    await page.locator(`[data-id="${id}"]`).getByRole('button', { name: 'Pay the rest' }).click(); await toast(page, 'Approved'); expect(one(`SELECT status FROM claims WHERE id='${id}'`)).toBe('approved');
    await until(() => Number(one(`SELECT COALESCE(SUM(amount),0) FROM payouts WHERE claim_id='${id}' AND status='paid'`)) === Number(amount), 'the second half to arrive'); await expect(page.locator(`[data-id="${id}"]`)).toHaveCount(0); await expect.poll(() => figure(page)).toBe(count - 1); await expect(page.locator('.side-link[data-page="/fraud"] .side-count')).toHaveText(new RegExp(`${count - 1}`), { timeout: 20000 });
  });
  test('“Reject” blocks the claim, keeps the first half, and tells the worker', async ({ page }) => {
    await open(page, '/fraud'); const [id] = waiting()[0]; const worker = one(`SELECT worker_id FROM claims WHERE id='${id}'`); await page.locator(`[data-id="${id}"]`).getByRole('button', { name: 'Reject' }).click(); await toast(page, 'Rejected');
    expect(one(`SELECT status FROM claims WHERE id='${id}'`)).toBe('blocked'); expect(one(`SELECT COUNT(*) FROM payouts WHERE claim_id='${id}' AND part='balance'`)).toBe('0'); expect(Number(one(`SELECT COUNT(*) FROM messages WHERE worker_id='${worker}' AND dedupe_key='rejected:${id}'`))).toBe(1);
    await page.getByRole('tab', { name: 'Blocked' }).click(); await expect(page.locator('section.card', { has: page.getByRole('tablist') }).getByText(one(`SELECT name FROM workers WHERE id='${worker}'`)).first()).toBeAttached();
  });
  test('the same buttons work in the table', async ({ page }) => {
    await open(page, '/fraud'); await page.getByRole('group', { name: 'Claims as' }).getByRole('button', { name: 'Table' }).click(); const [id] = waiting()[0]; await page.getByRole('row').locator(`[data-id="${id}"]`).getByRole('button', { name: 'Pay the rest' }).click(); await toast(page, 'Approved'); expect(one(`SELECT status FROM claims WHERE id='${id}'`)).toBe('approved');
  });
  test('deciding the last claim on the last page goes back a page instead of saying nothing is left', async ({ page }) => {
    const extra = waiting().slice(20).map((r) => `'${r[0]}'`).join() || "''"; sql(`UPDATE claims SET status='approved' WHERE id IN (${extra})`); // exactly 21 have to wait, however many storms came before
    const [ok] = sql("SELECT id FROM claims WHERE status='review' LIMIT 1"); const need = 21 - waiting().length; const made = sql(`SELECT id FROM claims WHERE status='approved' ORDER BY created_at LIMIT ${Math.max(0, need)}`).map((r) => `'${r[0]}'`).join() || "''"; expect(ok).toBeTruthy();
    sql(`UPDATE claims SET status='review',review_due_at=UTC_TIMESTAMP()+INTERVAL 1 DAY WHERE id IN (${made})`); const last = waiting();
    try {
      await open(page, '/fraud'); await page.getByRole('button', { name: 'Next' }).click(); await expect(page.getByText('2 of 2')).toBeVisible(); expect(last).toHaveLength(21); await page.locator(`[data-id="${last[20][0]}"]`).getByRole('button', { name: 'Reject' }).click(); await toast(page, 'Rejected');
      await expect(page.locator(`[data-id="${last[0][0]}"]`)).toBeVisible(); await expect(page.getByText('Nothing is waiting for review')).toHaveCount(0);
    } finally { sql(`UPDATE claims SET status='approved',review_due_at=NULL WHERE status='review' AND id IN (${made}); UPDATE claims SET status='review' WHERE id IN (${extra})`); }
  });
  test('an appeal sent from the chat can be paid or rejected', async ({ page }) => {
    const [first, second] = sql("SELECT w.phone,c.id,w.name FROM claims c JOIN workers w ON w.id=c.worker_id LEFT JOIN appeals a ON a.claim_id=c.id WHERE c.status='blocked' AND a.id IS NULL AND c.assessed_at>UTC_TIMESTAMP()-INTERVAL 40 HOUR GROUP BY 1,2,3 LIMIT 2");
    for (const [phone] of [first, second]) await api('POST', '/chat/inbound', { phone, text: 'APPEAL My phone was off', key: crypto.randomUUID() });
    await until(() => Number(one("SELECT COUNT(*) FROM appeals WHERE status='open'")) >= 2, 'the appeals'); await open(page, '/fraud?tab=appeals'); await expect(page.getByText('Said: My phone was off').first()).toBeVisible();
    const id = (claim) => one(`SELECT id FROM appeals WHERE claim_id='${claim}'`); const [yes, no] = [id(first[1]) || one(`SELECT MIN(id) FROM appeals WHERE status='open'`), one(`SELECT MAX(id) FROM appeals WHERE status='open'`)]; expect(yes).not.toBe(no);
    await page.locator(`[data-id="${yes}"]`).getByRole('button', { name: 'Pay' }).click(); await expect(page.locator(`[data-id="${yes}"]`)).toHaveCount(0); expect(one(`SELECT status FROM appeals WHERE id=${yes}`)).toBe('accepted'); expect(one(`SELECT c.status FROM claims c JOIN appeals a ON a.claim_id=c.id WHERE a.id=${yes}`)).toBe('approved');
    await until(() => Number(one(`SELECT COUNT(*) FROM payouts p JOIN appeals a ON a.claim_id=p.claim_id WHERE a.id=${yes} AND p.status='paid'`)) > 0, 'the appeal to be paid');
    await page.locator(`[data-id="${no}"]`).getByRole('button', { name: 'Reject' }).click(); await expect(page.locator(`[data-id="${no}"]`)).toHaveCount(0); expect(one(`SELECT status FROM appeals WHERE id=${no}`)).toBe('rejected');
  });
  test('a phone change asked for in chat moves the account, or doesn’t', async ({ page }) => {
    const [a, b] = [await join({ covered: false }), await join({ covered: false })]; const to = ['+910000088001', '+910000088002']; sql(`DELETE FROM phone_changes WHERE new_phone IN ('${to.join("','")}')`);
    for (const [i, w] of [a, b].entries()) await api('POST', '/chat/inbound', { phone: to[i], text: `MOVE ${w.phone} ${one(`SELECT upi_id FROM workers WHERE id='${w.id}'`)}`, key: crypto.randomUUID() });
    const id = (w) => one(`SELECT id FROM phone_changes WHERE worker_id='${w.id}'`); await until(() => id(a) && id(b), 'the requests'); const ids = [id(a), id(b)]; await open(page, '/fraud?tab=phones');
    await page.locator(`[data-id="${ids[0]}"]`).getByRole('button', { name: 'Approve' }).click(); await toast(page, 'Approved'); await page.locator(`[data-id="${ids[1]}"]`).getByRole('button', { name: 'Reject' }).click(); await toast(page, 'Rejected');
    expect(one(`SELECT phone FROM workers WHERE id='${a.id}'`)).toBe(to[0]); expect(one(`SELECT phone FROM workers WHERE id='${b.id}'`)).toBe(b.phone);
  });
});

test.describe('payouts', () => {
  test('a failed payout: “Send again”, then on hold, then paid once the UPI ID is right', async ({ page }) => {
    const [id, phone, claim] = sql("SELECT p.id,w.phone,p.claim_id FROM payouts p JOIN claims c ON c.id=p.claim_id JOIN workers w ON w.id=c.worker_id WHERE p.status='retrying' AND 1=(SELECT COUNT(*) FROM payouts q JOIN claims d ON d.id=q.claim_id WHERE d.worker_id=c.worker_id) LIMIT 1")[0]; await open(page, '/payouts?status=retrying');
    await expect(page.locator('.tile[data-status=retrying]')).toContainText(`${one("SELECT COUNT(*) FROM payouts WHERE status='retrying'")} payout`);
    await page.getByRole('region', { name: 'All payouts' }).getByRole('button', { name: 'Table' }).click(); await page.getByRole('row').filter({ hasText: one(`SELECT w.name FROM workers w WHERE w.phone='${phone}'`) }).getByRole('button', { name: 'Send again' }).click(); await toast(page, 'Payout queued');
    const tries = () => Number(one(`SELECT COUNT(*) FROM payout_attempts WHERE payout_id='${id}'`)); await until(() => tries() === 2, 'a second try at the bank');
    for (const n of [3, 4]) { await page.waitForTimeout(1100); sql(`UPDATE payouts SET next_attempt_at=NULL WHERE id='${id}'; UPDATE outbox SET available_at=UTC_TIMESTAMP() WHERE dedupe_key LIKE 'retry:${id}%' AND status='pending'`); await until(() => tries() === n, `try ${n}`); } // the 40 minutes between tries pass
    await until(() => one(`SELECT status FROM payouts WHERE id='${id}'`) === 'on_hold', 'the hold'); await page.getByRole('tab', { name: 'On hold' }).click(); await expect(page.getByRole('row').filter({ hasText: 'UPI ID not found' }).first()).toBeVisible();
    await api('POST', '/chat/inbound', { phone, text: 'correct1@upi', key: crypto.randomUUID() }); await until(() => one(`SELECT status FROM payouts WHERE id='${id}'`) === 'paid', 'the money'); await expect(page.locator('.tile[data-status=on_hold]')).toContainText(`${one("SELECT COUNT(*) FROM payouts WHERE status='on_hold'")} payout`); expect(one(`SELECT COUNT(*) FROM payouts WHERE claim_id='${claim}' AND part='main'`)).toBe('1');
    await page.goto(`${SITE}/payouts?open=${id}`); await expect(page.getByRole('dialog')).toContainText('Payment history');
  });
  test('tabs, search and pages show exactly what the database has', async ({ page }) => {
    await open(page, '/payouts'); const all = page.getByRole('region', { name: 'All payouts' }); const total = (q) => one(`SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id JOIN workers w ON w.id=c.worker_id WHERE ${q}`);
    await expect(all.getByText(`${total('1')} in total`)).toBeVisible(); await all.getByRole('tab', { name: 'Paid', exact: true }).click(); await expect(all.getByText(`${total("p.status='paid'")} in total`)).toBeVisible();
    await all.getByRole('button', { name: 'Next' }).click(); await expect(all.getByText(/^2 of/)).toBeVisible(); await all.getByRole('button', { name: 'Previous' }).click(); await expect(all.getByText(/^1 of/)).toBeVisible();
    const [name, ref] = sql("SELECT w.name,p.gateway_ref FROM payouts p JOIN claims c ON c.id=p.claim_id JOIN workers w ON w.id=c.worker_id WHERE p.status='paid' LIMIT 1")[0];
    for (const [q, w] of [[name, `p.status='paid' AND w.name LIKE '%${name}%'`], [ref, `p.gateway_ref='${ref}'`]]) { await all.getByLabel('Search payouts').fill(q); await page.keyboard.press('Enter'); await expect(all.getByText(`${total(w)} in total`)).toBeVisible(); }
    await all.getByLabel('Search payouts').fill('nobody at all'); await page.keyboard.press('Enter'); await expect(all.getByText('No payouts here')).toBeVisible();
    await page.goto(`${SITE}/payouts?page=999`); await expect(all.locator('.person, tbody tr').first()).toBeVisible(); // a page that no longer exists
    const paid = sql("SELECT ROUND(SUM(amount)),COUNT(*) FROM payouts WHERE status='paid'")[0]; await expect.poll(() => figure(page)).toBe(Number(paid[0])); await expect(page.getByText(`Paid so far, in ${paid[1]} payouts`)).toBeVisible();
  });
});

test.describe('workers', () => {
  test('every filter and the search give what the database gives', async ({ page }) => {
    await open(page, '/workers'); const total = (w) => one(`SELECT COUNT(*) FROM v_worker_summary v LEFT JOIN policies p ON p.worker_id=v.id AND p.status='active' AND UTC_TIMESTAMP() BETWEEN p.covers_from AND p.covers_until WHERE ${w}`); const says = (w) => (total(w) === '0' ? expect(page.getByText('No workers match')).toBeVisible() : expect(page.getByText(`${total(w)} in total`)).toBeVisible()); expect(await figure(page)).toBe(Number(total('1')));
    for (const [label, column, values] of [['City', 'v.city', ['Bengaluru', 'Chennai', 'Delhi', 'Mumbai']], ['Plan', 'p.plan_code', ['basic', 'plus', 'pro']], ['Status', 'v.status', ['active', 'held', 'suspended']]]) { for (const v of values) { await page.getByLabel(label, { exact: true }).selectOption(v); await says(`${column}='${v}'`); } await page.getByLabel(label, { exact: true }).selectOption(''); }
    await says('1'); for (const q of ['Ajay', '560034', 'Adyar', '100%', "O'Neil"]) { await page.getByLabel('Search workers').fill(q); await says(`(v.name LIKE '%${q.replace("'", "''").replace('%', '\\%')}%' OR v.phone LIKE '%${q.replace("'", "''").replace('%', '\\%')}%' OR v.pincode LIKE '%${q.replace("'", "''").replace('%', '\\%')}%' OR v.area LIKE '%${q.replace("'", "''").replace('%', '\\%')}%')`); }
  });
  test('“Release” frees an account that is on hold, and the list shows it at once', async ({ page }) => {
    const w = await join({ covered: false }); sql(`UPDATE workers SET status='held' WHERE id='${w.id}'`); await open(page, '/workers'); await page.getByLabel('Status', { exact: true }).selectOption('held'); await page.getByRole('button', { name: 'Table' }).click(); await page.getByRole('button', { name: w.name }).click(); const box = page.getByRole('dialog', { name: w.name }); await box.getByRole('button', { name: 'Release' }).click(); await toast(page, 'Account released');
    await expect(box.getByRole('button', { name: 'Release' })).toHaveCount(0); expect(one(`SELECT status FROM workers WHERE id='${w.id}'`)).toBe('active'); await box.getByRole('button', { name: 'Close' }).click(); await expect(page.getByRole('button', { name: w.name })).toHaveCount(0, { timeout: 5000 });
  });
});

test.describe('settings', () => {
  test('every field is saved, checked, and used by the rest of the system', async ({ page }) => {
    const plans = () => sql('SELECT code,ROUND(weekly_price),coverage_pct FROM plans ORDER BY weekly_price'); const was = await api('GET', '/settings'); await open(page, '/settings'); const boxes = page.locator('form', { has: page.getByRole('button', { name: 'Save changes' }) }).locator('input'); await expect(boxes.first()).toBeVisible(); const old = await boxes.evaluateAll((els) => els.map((e) => e.value));
    try {
      const next = old.map((v) => String(Number(v) + 3)); for (const [i, v] of next.entries()) await boxes.nth(i).fill(v); await page.getByRole('button', { name: 'Save changes' }).click(); await toast(page, 'Settings saved');
      expect(plans()).toEqual([['basic', '72', '43'], ['plus', '92', '53'], ['pro', '102', '73']]); await expect.poll(() => figure(page)).toBe(68); await expect(card(page, 'Recent admin activity').getByRole('listitem').first()).toContainText('settings saved', { timeout: 5000 });
      await page.reload(); await expect(boxes.first()).toBeVisible(); expect(await boxes.evaluateAll((els) => els.map((e) => e.value))).toEqual(next);
      const w = await join({ covered: false }); await w.say('RENEW'); await until(() => Number(one(`SELECT COUNT(*) FROM messages WHERE phone='${w.phone}' AND body LIKE '%₹92%'`)) > 0, 'the new price in the chat');
      await page.goto(`${SITE}/heatmap`); await expect(page.locator('.sky-value')).toBeVisible(); expect((await api('GET', '/settings')).body.trigger_score).toBe(68);
      await page.goto(`${SITE}/settings`); await boxes.first().fill('0'); await page.getByRole('button', { name: 'Save changes' }).click(); expect(await boxes.first().evaluate((e) => e.validity.valid)).toBe(false); expect(plans()[0][1]).toBe('72'); // a wrong price never leaves the page
    } finally { await api('PUT', '/settings', { trigger_score: was.body.trigger_score, loss_ratio_alert: was.body.loss_ratio_alert, city_baseline: was.body.city_baseline, plans: was.body.plans.map((p) => ({ code: p.code, weekly_price: p.weekly_price, coverage_pct: p.coverage_pct })) }); }
  });
  test('a date can be added to the calendar and removed, and a backwards one is explained', async ({ page }) => {
    await open(page, '/settings'); const box = card(page, 'Calendar'); const add = async (from, to) => { await box.getByLabel('Name').fill('Button test day'); await box.getByLabel('Type').selectOption('scheduled'); await box.getByLabel('City').selectOption('Delhi'); await box.getByLabel('From').fill(from); await box.getByLabel('To').fill(to); await box.getByRole('button', { name: 'Add', exact: true }).click(); };
    await add('2027-02-10', '2027-02-09'); await toast(page, 'The end date is before the start date'); problems = []; expect(one("SELECT COUNT(*) FROM calendar_events WHERE name='Button test day'")).toBe('0');
    await add('2027-02-10', '2027-02-11'); await toast(page, 'Date added'); expect(sql("SELECT kind,city,start_date,end_date FROM calendar_events WHERE name='Button test day'")).toEqual([['scheduled', 'Delhi', '2027-02-10', '2027-02-11']]); expect(await box.getByLabel('Name').inputValue()).toBe('');
    await box.locator('li, tr').filter({ hasText: 'Button test day' }).getByRole('button', { name: 'Remove' }).click(); await toast(page, 'Date removed'); await expect(box.getByText('Button test day')).toHaveCount(0); expect(one("SELECT COUNT(*) FROM calendar_events WHERE name='Button test day'")).toBe('0');
  });
  test('a damaged job never holds up anybody else’s', async ({ page }) => {
    sql("INSERT INTO outbox (topic,job,payload,available_at,created_at,updated_at) VALUES ('gone','old.job','{}',UTC_TIMESTAMP(),UTC_TIMESTAMP(),UTC_TIMESTAMP())"); await until(() => one("SELECT status FROM outbox WHERE topic='gone'") === 'dead', 'it to be set aside', 8000); const run = await storm('560066', 'storm', 1); expect(run.finished).toBe(true);
    await open(page, '/settings'); await expect(card(page, 'Failed jobs').getByText('There is no queue called gone')).toBeVisible(); sql("DELETE FROM outbox WHERE topic='gone'");
  });
  test('“Try again” really runs a failed job again', async ({ page }) => {
    sql("DELETE FROM outbox WHERE job='nothing.here'; INSERT INTO outbox (topic,job,payload,status,attempts,last_error,available_at,created_at,updated_at) VALUES ('messages','nothing.here','{}','dead',5,'LookupError: nothing.here',UTC_TIMESTAMP(),UTC_TIMESTAMP(),UTC_TIMESTAMP())");
    await open(page, '/settings'); await card(page, 'Failed jobs').getByRole('button', { name: 'Try again' }).click(); await toast(page, 'Job queued again'); await expect(card(page, 'Failed jobs').getByRole('button', { name: 'Try again' })).toHaveCount(0); await until(() => ['1', '2', '3'].includes(one("SELECT attempts FROM outbox WHERE job='nothing.here'")), 'a new try'); sql("DELETE FROM outbox WHERE job='nothing.here'");
  });
});

test.describe('chat simulator', () => {
  test('one-click sign-up, skip the wait, all twelve commands, the reply buttons and offline all do their work', async ({ page }) => {
    await open(page, '/simulator'); await page.getByRole('button', { name: 'New worker' }).click(); const phone = `+${(await page.getByText('Chat simulator, as').textContent()).replace(/\D/g, '')}`; const id = () => one(`SELECT id FROM workers WHERE phone='${phone}'`);
    await page.getByRole('button', { name: 'Sign up in one click' }).click(); await toast(page, 'Signed up.'); await until(id, 'the sign-up'); await until(() => Number(one(`SELECT COUNT(*) FROM policies WHERE worker_id='${id()}'`)) === 1, 'the cover');
    await page.getByRole('button', { name: 'Skip the wait' }).click(); await toast(page, 'Cover has started.'); expect(one(`SELECT covers_from<=UTC_TIMESTAMP() FROM policies WHERE worker_id='${id()}'`)).toBe('1');
    const out = () => one(`SELECT COUNT(*) FROM messages WHERE phone='${phone}' AND direction='out'`); const kinds = {};
    for (const c of ['STATUS', 'RISK', 'REPORT', 'START', 'STOP', 'RENEW', 'SHIFT', 'LANG', 'PROFILE', 'HISTORY', 'APPEAL', 'HELP']) { const n = out(); await page.getByRole('button', { name: c, exact: true }).click(); await until(() => out() !== n, `an answer to ${c}`); kinds[c] = one(`SELECT kind FROM messages WHERE phone='${phone}' AND direction='out' ORDER BY id DESC LIMIT 1`); if (c === 'START') expect(one(`SELECT COUNT(*) FROM work_sessions WHERE worker_id='${id()}' AND ended_at IS NULL`)).toBe('1'); }
    expect(kinds).toEqual({ STATUS: 'status_response', RISK: 'area_risk', REPORT: 'week_report', START: 'start_link', STOP: 'shift_stopped', RENEW: 'ask_plan', SHIFT: 'ask_shift', LANG: 'welcome', PROFILE: 'profile_link', HISTORY: 'history_link', APPEAL: 'appeal_none', HELP: 'help' }); expect(one(`SELECT COUNT(*) FROM work_sessions WHERE worker_id='${id()}' AND ended_at IS NULL`)).toBe('0');
    await page.getByRole('button', { name: 'SHIFT', exact: true }).click(); const chat = page.locator('[aria-live=polite]').first(); const was = one(`SELECT shift FROM workers WHERE id='${id()}'`); await expect(chat.getByRole('button').first()).toBeVisible(); await expect.poll(() => one(`SELECT kind FROM messages WHERE phone='${phone}' AND direction='out' ORDER BY id DESC LIMIT 1`)).toBe('ask_shift'); await page.waitForTimeout(900); await chat.getByRole('button').first().click(); await until(() => one(`SELECT shift FROM workers WHERE id='${id()}'`) !== was, 'the new shift');
    await page.getByRole('button', { name: 'Take phone offline' }).click(); await expect(page.getByText('This phone is offline')).toBeVisible(); await page.getByRole('button', { name: 'HELP', exact: true }).click(); await expect(page.getByText('Text message (chat was offline)').last()).toBeVisible(); await page.getByRole('button', { name: 'Put phone back online' }).click(); await expect(page.getByText('This phone is offline')).toHaveCount(0);
    await page.getByPlaceholder('Type a message').fill('status'); await page.getByRole('button', { name: 'Send', exact: true }).click(); await expect(page.getByPlaceholder('Type a message')).toHaveValue(''); await expect.poll(() => one(`SELECT kind FROM messages WHERE phone='${phone}' AND direction='out' ORDER BY id DESC LIMIT 1`)).toBe('status_response');
  });
  test('commands pressed quickly one after another are all answered, in order', async ({ page }) => {
    const w = await join({ covered: false }); await open(page, '/simulator'); await page.getByRole('button', { name: new RegExp(w.name) }).click(); await expect(page.getByText(`Chat simulator, as ${w.name}`)).toBeVisible();
    await page.route('**/chat/inbound', async (r) => { await new Promise((go) => { setTimeout(go, 500); }); await r.continue(); }); // a slow connection
    for (const c of ['STATUS', 'RISK', 'REPORT', 'HELP']) await page.getByRole('button', { name: c, exact: true }).click();
    await expect.poll(() => sql(`SELECT body FROM messages WHERE phone='${w.phone}' AND direction='in' ORDER BY id DESC LIMIT 4`).map((x) => x[0]).reverse()).toEqual(['STATUS', 'RISK', 'REPORT', 'HELP']);
    await page.getByRole('button', { name: 'HELP', exact: true }).click(); await page.getByPlaceholder('Type a message').fill('half a sent'); await page.waitForTimeout(1200); await expect(page.getByPlaceholder('Type a message')).toHaveValue('half a sent'); // an answer never wipes what is being typed
  });
  test('a sign-up can be done by pressing the buttons in the chat, step by step', async ({ page }) => {
    await open(page, '/simulator'); await page.getByRole('button', { name: 'New worker' }).click(); const phone = `+${(await page.getByText('Chat simulator, as').textContent()).replace(/\D/g, '')}`; const chat = page.locator('[aria-live=polite]').first(); const type = async (t) => { await page.getByPlaceholder('Type a message').fill(t); await page.getByRole('button', { name: 'Send', exact: true }).click(); await expect(page.getByPlaceholder('Type a message')).toHaveValue(''); };
    await type('JOIN'); const texts = { 4: '482913750166', 5: 'handmade@upi' };
    for (let step = 1; step <= 8; step += 1) { await expect(chat.getByText(`Step ${step} of 8`)).toBeVisible(); if (texts[step]) await type(texts[step]); else if (step === 6) for (const b of ['Bengaluru', 'HSR Layout', 'Continue']) await chat.getByRole('button', { name: new RegExp(b) }).click(); else await chat.locator('div > button').first().click(); }
    await until(() => one(`SELECT COUNT(*) FROM policies p JOIN workers w ON w.id=p.worker_id WHERE w.phone='${phone}'`) === '1', 'the cover'); expect(one(`SELECT GROUP_CONCAT(p.pincode) FROM worker_pincodes p JOIN workers w ON w.id=p.worker_id WHERE w.phone='${phone}'`)).toBe('560102');
  });
});

test.describe('everything around the pages', () => {
  test('a change made in one window appears in another by itself', async ({ browser }) => {
    const [a, b] = await Promise.all([0, 1].map(async () => (await browser.newContext()).newPage())); await open(b, '/payouts'); const before = Number(one("SELECT COUNT(*) FROM payouts WHERE status='paid'")); await expect(b.getByText(`Paid so far, in ${before} payouts`)).toBeVisible(); await expect(b.getByText('Live', { exact: true })).toBeVisible();
    await open(a, '/dashboard'); await storm('560102', 'smog', 1); const after = one("SELECT COUNT(*) FROM payouts WHERE status='paid'"); expect(Number(after)).toBeGreaterThan(before); await expect(b.getByText(`Paid so far, in ${after} payouts`)).toBeVisible({ timeout: 5000 });
  });
  test('the numbers on every page are the numbers in the database', async ({ page }) => {
    await until(async () => (await api('GET', '/dashboard')).body.active_workers === Number(one("SELECT COUNT(DISTINCT p.worker_id) FROM policies p JOIN workers w ON w.id=p.worker_id WHERE p.status='active' AND w.status='active' AND UTC_TIMESTAMP() BETWEEN p.covers_from AND p.covers_until")), 'the dashboard to be fresh', 20000);
    await open(page, '/dashboard'); expect(await figure(page)).toBe((await api('GET', '/dashboard')).body.active_workers); const today = one("SELECT COALESCE(ROUND(SUM(amount)),0) FROM payouts WHERE status='paid' AND DATE(CONVERT_TZ(paid_at,'+00:00','+05:30'))=DATE(CONVERT_TZ(UTC_TIMESTAMP(),'+00:00','+05:30'))"); expect(Math.abs((await api('GET', '/dashboard')).body.today.payouts - Number(today))).toBeLessThan(1);
    await page.goto(`${SITE}/analytics`); const sum = Number(one("SELECT ROUND(SUM(payouts)) FROM v_daily_money WHERE day>=DATE(CONVERT_TZ(UTC_TIMESTAMP(),'+00:00','+05:30'))-INTERVAL 56 DAY")); await expect.poll(async () => Math.abs(rupees((await page.locator('.sky-figure').textContent()).split(':')[1]) - sum)).toBeLessThan(2);
    await page.goto(`${SITE}/heatmap`); const top = one('SELECT score FROM dci_logs d JOIN (SELECT MAX(id) i FROM dci_logs GROUP BY pincode) x ON x.i=d.id ORDER BY score DESC LIMIT 1'); await expect.poll(() => figure(page)).toBe(Math.round(Number(top)));
    await page.goto(`${SITE}/fraud`); await expect.poll(() => figure(page)).toBe(Number(one("SELECT COUNT(*) FROM claims WHERE status='review' AND assessed_at>UTC_TIMESTAMP()-INTERVAL 30 DAY")));
  });
  test('the search box opens in front of an open panel, and Escape closes only the search box', async ({ page }) => {
    await open(page, '/heatmap?area=560034'); await expect(page.getByRole('dialog', { name: /Koramangala/ })).toBeVisible(); await page.keyboard.press('Control+k'); const box = page.getByRole('dialog', { name: 'Search or jump to' }); await expect(box).toBeVisible(); await page.keyboard.press('Escape'); await expect(box).toHaveCount(0); await expect(page.getByRole('dialog', { name: /Koramangala/ })).toBeVisible();
    await page.keyboard.press('Control+k'); await box.getByRole('option', { name: /^Settings/ }).click({ timeout: 5000 }); await expect(page).toHaveURL(/settings$/);
  });
  test('each notification leads to its page, and the search box opens workers, areas and payments', async ({ page }) => {
    await open(page, '/analytics'); const [name, id] = sql('SELECT name,id FROM workers WHERE is_sample ORDER BY name LIMIT 1')[0]; const ref = one("SELECT gateway_ref FROM payouts WHERE status='paid' LIMIT 1");
    for (const [q, where] of [[name, /workers\?open=/], ['560102', /heatmap\?area=560102/], [ref, new RegExp(`payouts\\?q=${ref}`)], ['settings', /\/settings$/]]) { await page.keyboard.press('Control+k'); await page.getByRole('combobox').fill(q); await expect(page.locator('.palette-state')).toHaveText('Arrows to move, Enter to open'); await (q === '560102' ? page.getByRole('group', { name: 'Areas' }).getByRole('option') : page.getByRole('option')).first().click(); await expect(page).toHaveURL(where); await page.goto(`${SITE}/analytics`); await expect(page.locator('.sky-title h1')).toBeVisible(); } expect(id).toBeTruthy();
    const kinds = { ': disruption score': /\/heatmap/, 'waiting for review': /\/fraud/, 'new appeal': /tab=appeals/, 'on hold': /status=on_hold/ }; await page.getByRole('button', { name: /^Notifications/ }).click(); await expect(page.locator('.app-top .divide-y button').first()).toBeVisible(); const texts = await page.locator('.app-top .divide-y button').allTextContents(); await page.goto(`${SITE}/analytics`);
    for (const [part, where] of Object.entries(kinds)) { if (!texts.some((t) => t.includes(part))) continue; await page.getByRole('button', { name: /^Notifications/ }).click(); await page.locator('.app-top .divide-y button').filter({ hasText: part }).first().click(); await expect(page).toHaveURL(where); }
  });
  test('a visitor, and somebody without a login, can’t do what only an admin may, even without the page', async () => {
    const id = one('SELECT id FROM workers LIMIT 1'); const before = one('SELECT GROUP_CONCAT(weekly_price) FROM plans');
    for (const [method, path, body] of [['POST', `/workers/${id}/release`], ['POST', '/claims/x/review', { approve: true }], ['POST', '/appeals/1', { approve: true }], ['POST', '/phone-changes/1', { approve: true }], ['POST', '/payouts/x/retry'], ['PUT', '/settings', { trigger_score: 30, plans: [{ code: 'pro', weekly_price: 1, coverage_pct: 100 }] }], ['POST', '/calendar', { kind: 'festival', name: 'zz', start_date: '2027-01-01', end_date: '2027-01-01' }], ['DELETE', '/calendar/1'], ['POST', '/jobs/1/retry'], ['POST', '/demo/reset'], ['GET', '/activity']]) {
      expect((await api(method, path, body, 'demo')).status, `visitor ${method} ${path}`).toBe(403); expect((await api(method, path, body, null)).status, `nobody ${method} ${path}`).toBe(401); }
    expect(one('SELECT GROUP_CONCAT(weekly_price) FROM plans')).toBe(before);
  });
  test('log out ends the session on the server too', async ({ page }) => {
    const mine = await (await fetch(`${SITE}/api/v1/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'admin@gigkavach.local', password: process.env.ADMIN_PASSWORD }) })).json(); await page.goto(`${SITE}/login`); await page.evaluate((s) => localStorage.setItem('gk.staff', JSON.stringify(s)), mine); await page.goto(`${SITE}/dashboard`); await page.getByRole('button', { name: 'Log out' }).click(); await expect(page).toHaveURL(/login/); problems = [];
    await expect.poll(async () => (await fetch(`${SITE}/api/v1/auth/me`, { headers: { Authorization: `Bearer ${mine.access_token}` } })).status).toBe(401); await page.goto(`${SITE}/settings`); await expect(page).toHaveURL(/login/);
  });
  test('“Reset demo data” asks first, then really loads fresh data', async ({ page }) => {
    await open(page, '/demo'); const count = () => Number(one('SELECT COUNT(*) FROM workers')); const before = count(); await page.getByRole('button', { name: 'Reset demo data' }).click(); await page.getByRole('button', { name: 'Cancel' }).click(); await expect(page.getByRole('button', { name: 'Reset demo data' })).toBeVisible(); expect(count()).toBe(before); expect(before).toBeGreaterThan(200);
    await page.getByRole('button', { name: 'Reset demo data' }).click(); await page.getByRole('button', { name: 'Yes, remove everything' }).click(); await expect(page.locator('[aria-live=polite]').getByText('Fresh demo data loaded')).toBeVisible({ timeout: 40000 }); expect(count()).toBe(200); expect(one('SELECT COUNT(*) FROM demo_runs')).toBe('0'); await expect(page.locator('.side-link[data-page="/fraud"] .side-count')).toHaveCount(0, { timeout: 5000 });
    await page.getByRole('link', { name: 'Workers', exact: true }).click(); await expect.poll(() => figure(page)).toBe(200);
  });
});
