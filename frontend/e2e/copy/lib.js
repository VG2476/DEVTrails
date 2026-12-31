import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

/** These tests change and delete data, so they only ever talk to the separate copy that scripts/test-buttons.sh starts. */
export const SITE = 'http://localhost:8090';
const API = `${SITE}/api/v1`;
const env = Object.fromEntries(readFileSync(new URL('../../../.env', import.meta.url), 'utf8').split('\n').map((l) => l.match(/^(\w+)=(.*)$/)).filter(Boolean).map((m) => [m[1], m[2]]));

/** Asks the copy's own database, so a test never trusts the screen or the API alone. */
export function sql(query) {
  const out = execFileSync('docker', ['exec', '-i', 'gkcopy-mysql-1', 'sh', '-c', 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -N -uroot --default-character-set=utf8mb4 gigkavach'], { input: query, encoding: 'utf8' });
  return out.split('\n').filter(Boolean).map((l) => l.split('\t'));
}
export const one = (query) => sql(query)[0]?.[0];

const sessions = {};
export async function session(who = 'admin') {
  if (!sessions[who]) {
    const kept = process.env[`GK_${who}`];
    if (kept) sessions[who] = JSON.parse(kept);
    else {
      const r = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: `${who}@gigkavach.local`, password: env[`${who.toUpperCase()}_PASSWORD`] }) });
      if (!r.ok) throw new Error(`login ${who}: ${r.status}`);
      sessions[who] = await r.json(); process.env[`GK_${who}`] = JSON.stringify(sessions[who]);
    }
  }
  return sessions[who];
}
export async function api(method, path, body, who = 'admin') {
  const s = who && await session(who);
  const r = await fetch(API + path, { method, headers: { 'Content-Type': 'application/json', ...(s && { Authorization: `Bearer ${s.access_token}` }) }, body: body && JSON.stringify(body) });
  return { status: r.status, body: await r.json().catch(() => null) };
}
export const until = async (check, what, ms = 40000) => { const end = Date.now() + ms; for (;;) { const v = await check(); if (v) return v; if (Date.now() > end) throw new Error(`waited too long for ${what}`); await new Promise((r) => { setTimeout(r, 400); }); } };

let n = 0;
/** Somebody new, signed up through the chat like a real person. */
export async function join({ pincode = '560034', upi, covered = true } = {}) {
  n += 1; const phone = `+9100000${String(10000 + ((Date.now() + n * 7919) % 89999))}`; const say = (text) => api('POST', '/chat/inbound', { phone, text, key: crypto.randomUUID() });
  for (const step of ['JOIN', '1', '1', '2', String(1e11 + Math.floor(Math.random() * 8e11)), upi || `t${phone.slice(-5)}@upi`, pincode, '2', 'PAY']) {
    const before = one(`SELECT COUNT(*) FROM messages WHERE phone='${phone}' AND direction='out'`); await say(step);
    await until(() => one(`SELECT COUNT(*) FROM messages WHERE phone='${phone}' AND direction='out'`) !== before || one(`SELECT COUNT(*) FROM messages WHERE phone='${phone}' AND direction='in' AND body='${step}'`) !== '0', `the answer to ${step}`);
  }
  const id = await until(() => one(`SELECT id FROM workers WHERE phone='${phone}'`), 'the sign-up');
  if (covered) await until(async () => (await api('POST', '/demo/skip-wait', { phone })).status === 200, 'cover to start');
  return { id, phone, say, name: one(`SELECT name FROM workers WHERE id='${id}'`) };
}
export async function storm(pincode, kind = 'storm', hours = 2) {
  const r = await api('POST', '/demo/storm', { pincode, kind, hours }); if (r.status !== 202) throw new Error(JSON.stringify(r));
  return until(async () => { const p = (await api('GET', `/demo/storm/${r.body.id}`)).body; return p.finished && p; }, 'the storm to finish', 60000);
}
