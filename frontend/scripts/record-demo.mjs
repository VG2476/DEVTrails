// Saves a real run of the system to public/recorded.json, so the website works while the server is off.
// Usage, with the stack running: npm run record
import { readFileSync, writeFileSync } from 'node:fs';

const env = Object.fromEntries(readFileSync('../.env', 'utf8').split('\n').filter((l) => /^\w+=/.test(l)).map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]));
const base = `${process.env.SITE || 'http://localhost:8080'}/api/v1`;
let token;
const call = async (method, path, body) => {
  const r = await fetch(base + path, { method, headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) }, body: body && JSON.stringify(body) });
  if (!r.ok) throw new Error(`${method} ${path}: ${r.status}`);
  return r.json();
};
// Logging in as the demo visitor means phone numbers and UPI IDs arrive already masked.
token = (await call('POST', '/auth/login', { email: 'demo@gigkavach.local', password: env.DEMO_PASSWORD })).access_token;

const storm = [];
const { id } = await call('POST', '/demo/storm', { pincode: '560034', kind: 'storm', hours: 2 });
const began = Date.now();
for (;;) {
  const body = { ...(await call('GET', `/demo/storm/${id}`)), id: 'recorded' };
  if (JSON.stringify(body) !== JSON.stringify(storm.at(-1)?.body)) storm.push({ ms: Date.now() - began, body });
  if (body.finished) break;
  if (Date.now() - began > 60000) throw new Error('the storm did not finish');
  await new Promise((r) => setTimeout(r, 150));
}
storm[0].ms = 0;
await new Promise((r) => setTimeout(r, 20000)); // let the short-lived dashboard cache expire

const get = {};
// Real people who joined through Telegram are left out: this file is public.
const save = async (path) => {
  const answer = await call('GET', path);
  if (path.startsWith('/workers?')) answer.items = answer.items.filter((w) => w.sample);
  return (get[path] = answer);
};
for (const path of ['/dashboard', '/zones', '/health/detail', '/monitoring', '/notifications', '/settings', '/calendar', '/jobs/dead', '/analytics?weeks=4', '/analytics?weeks=8', '/fraud', '/appeals', '/phone-changes', '/chat/contacts',
  ...['review', 'blocked', 'approved'].map((s) => `/claims?page=1&size=20&status=${s}`), ...['paid', 'retrying', 'on_hold', 'lapsed'].map((s) => `/payouts?page=1&size=20&status=${s}`)]) await save(path);
for (const z of get['/zones']) await save(`/zones/${z.pincode}`);
for (const kind of ['workers', 'payouts']) for (const page of [1, 2, 3]) for (const item of (await save(`/${kind}?page=${page}&size=20`)).items) await save(`/${kind}/${item.id}`);
for (const c of get['/chat/contacts'].slice(0, 15)) await save(`/chat/${c.phone}/messages`);
for (const c of get['/chat/contacts'].slice(0, 3)) for (const m of get[`/chat/${c.phone}/messages`].messages.filter((x) => x.view?.card)) {
  const path = `/chat/${c.phone}/cards/${m.id}`;
  const picture = await fetch(base + path, { headers: { Authorization: `Bearer ${token}` } });
  if (picture.ok) get[path] = `data:image/jpeg;base64,${Buffer.from(await picture.arrayBuffer()).toString('base64')}`;
}
writeFileSync('public/recorded.json', JSON.stringify({ recorded_at: new Date().toISOString(), get, storm }));
console.log(`Saved ${Object.keys(get).length} pages and ${storm.length} storm steps`);
