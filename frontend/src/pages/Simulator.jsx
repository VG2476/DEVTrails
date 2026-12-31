import { useEffect, useRef, useState } from 'react';
import { Check, CheckCheck, Clock3, Plus, Send, TriangleAlert, WifiOff } from 'lucide-react';
import { staff } from '../api/client';
import { Mark } from '../components/common/Mark';
import { Badge, Button, Card, Loaded, PageTitle } from '../components/common/ui';
import { useLive, useToast } from '../context/live';
import { useAction, useData } from '../hooks/useData';
import { LANGUAGES, time } from '../utils/format';

const digits = (n) => Array.from(crypto.getRandomValues(new Uint8Array(n)), (b) => b % 10).join('');
// Numbers starting 00000 don't exist in India, so a real person can never be messaged.
const newPhone = () => `+9100000${1 + Number(digits(1)) % 9}${digits(4)}`;
const pretty = (p) => `${p.slice(0, 3)} ${p.slice(3, 8)} ${p.slice(8)}`;
const TICKS = { queued: [Clock3, 'waiting'], sent: [Check, 'sent'], delivered: [CheckCheck, 'delivered'], read: [CheckCheck, 'read'], failed: [TriangleAlert, 'not delivered'] };
const COMMANDS = ['STATUS', 'RISK', 'REPORT', 'START', 'STOP', 'RENEW', 'SHIFT', 'LANG', 'PROFILE', 'HISTORY', 'APPEAL', 'HELP'];

const linkify = (text) => text.split(/(https?:\/\/\S+)/).map((part, i) => (i % 2 ? <a key={i} href={part} target="_blank" rel="noreferrer" className="underline text-blue-700 dark:text-blue-300 break-all">{part}</a> : part));

/** The sign-up form is one message that changes, so earlier steps and typed answers are left out. */
function compact(messages) {
  const last = messages.findLastIndex((m) => m.view?.step || m.kind === 'onboarding_complete');
  const first = messages.findIndex((m) => m.view?.step);
  return first < 0 ? messages : messages.filter((m, i) => i < first || i >= last || (m.direction === 'out' && !m.view?.step));
}

function CardImage({ path, version, alt }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let live = true; let made;
    staff.image(path).then((url) => { made = url; if (live) setSrc(url); }).catch(() => {});
    return () => { live = false; if (made?.startsWith('blob:')) URL.revokeObjectURL(made); };
  }, [path, version]);
  return src ? <img src={src} alt={alt} className="block w-full aspect-[1080/680] rounded-lg mb-2" /> : <div className="w-full aspect-[1080/680] rounded-lg mb-2 bg-[#0f2d4a] animate-pulse" />;
}

const MARKS = { done: 'bg-emerald-500 border-emerald-500', now: 'border-emerald-500 bg-white dark:bg-[#17293f] ring-4 ring-emerald-500/25', todo: 'border-gray-300 dark:border-gray-600', bad: 'bg-red-500 border-red-500' };

/** The same design the Telegram bot uses, from the same description. */
function Rich({ m, path }) {
  const v = m.view;
  return (
    <>
      {v.step && <div className="mb-2"><div className="h-1.5 rounded-full bg-gray-200 dark:bg-gray-700 overflow-hidden"><div className="h-full bg-emerald-500 transition-all" style={{ width: `${(100 * v.step[0]) / v.step[1]}%` }} /></div><span className="text-xs opacity-70">Step {v.step[0]} of {v.step[1]}</span></div>}
      {v.card && <CardImage path={`${path}/cards/${m.id}`} version={v.timeline.length} alt={`${v.card} card. ${m.body}`} />}
      {v.title && <strong className="block font-semibold">{v.title}</strong>}
      {v.timeline.length > 0 && <ol className="my-2">{v.timeline.map((t, i) => <li key={t.label} className="relative flex items-center gap-2.5 py-1">{i > 0 && <span className="absolute left-[5px] bottom-1/2 h-full w-0.5 bg-gray-200 dark:bg-gray-700" />}<span className={`relative w-3 h-3 shrink-0 rounded-full border-2 ${MARKS[t.state]}`} /><span className={t.state === 'now' ? 'font-semibold' : t.state === 'todo' ? 'opacity-60' : ''}>{t.label}</span></li>)}</ol>}
      {v.lines.map((line) => <span key={line} className="block">{linkify(line)}</span>)}
      {v.error && <span className="block mt-2 pl-2 border-l-2 border-red-500 text-red-700 dark:text-red-300">{v.error}</span>}
      {v.details && <details className="mt-2 pl-2 border-l-2 border-emerald-500"><summary className="cursor-pointer font-medium">{v.details.title}</summary>{v.details.lines.map((line) => <span key={line} className="block">{line}</span>)}</details>}
    </>
  );
}

const STYLES = { primary: 'bg-sky-600 text-white', success: 'bg-emerald-600 text-white', danger: 'bg-red-600 text-white' };
const PLAIN = 'bg-white dark:bg-[#17293f] text-[#0f2d4a] dark:text-gray-100 hover:bg-gray-50 dark:hover:bg-gray-700';

function Bubble({ m, last, onSend, path }) {
  const mine = m.direction === 'in';
  const [Icon, label] = TICKS[m.status] || TICKS.sent;
  const rows = m.view?.rows || (last && m.buttons.length ? [m.buttons] : []);
  return (
    <div className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
      <div className={`${m.view?.card ? 'w-[92%]' : 'max-w-[88%]'} rounded-2xl px-3 py-2 text-sm shadow-sm whitespace-pre-wrap break-words ${m.channel === 'sms' ? 'bg-blue-50 dark:bg-blue-950 border border-blue-300 dark:border-blue-800' : mine ? 'bg-[#c9f2df] dark:bg-[#0b5a41]' : 'bg-white dark:bg-[#17293f]'} ${m.status === 'failed' ? 'opacity-60' : ''}`}>
        {m.channel === 'sms' && <span className="block text-xs font-semibold mb-1">Text message (chat was offline)</span>}
        {m.view ? <Rich m={m} path={path} /> : linkify(m.body)}
        <span className="flex justify-end items-center gap-1 text-[10px] opacity-70 mt-1">{time(m.created_at)}{!mine && <Icon aria-label={label} className={`w-3.5 h-3.5 ${m.status === 'read' ? 'text-emerald-600' : ''}`} />}</span>
      </div>
      {last && onSend && rows.length > 0 && <div className="w-[92%] mt-1.5 space-y-1.5">{rows.map((row, i) => <div key={i} className="flex gap-1.5">{row.map((b) => {
        const look = `flex-1 min-w-0 px-2 py-2 rounded-lg text-sm font-medium text-center shadow-sm transition-colors ${STYLES[b.style] || PLAIN}`;
        return b.url ? <a key={b.label} href={b.url} target="_blank" rel="noreferrer" className={look}>{b.label}</a> : <button key={b.send} type="button" onClick={() => onSend(b.send)} className={look}>{b.label}</button>;
      })}</div>)}</div>}
    </div>
  );
}

function Phone({ phone, name, telegram, onJoined }) {
  const { status, subscribe } = useLive();
  const notify = useToast();
  const chat = useData(`/chat/${phone}/messages`, { every: status === 'live' ? 15000 : 2500 });
  const [text, setText] = useState('');
  const [busy, run] = useAction(notify);
  const end = useRef(null);
  const timer = useRef(null);
  const reload = chat.reload;
  useEffect(() => subscribe((e) => { if ((e.type === 'chat' && e.phone === phone) || e.type === 'claims' || e.type === 'payouts') { clearTimeout(timer.current); timer.current = setTimeout(reload, 150); } }), [subscribe, phone, reload]);
  const messages = compact(chat.data?.messages || []);
  const lastId = messages.at(-1)?.id;
  useEffect(() => { end.current?.scrollTo(0, end.current.scrollHeight); }, [lastId, messages.length]);

  const post = (body) => staff.post('/chat/inbound', { phone, text: body, key: crypto.randomUUID() });
  // Messages go out one after another, so a command pressed while the last one is on its way isn't lost.
  const line = useRef(Promise.resolve());
  const send = (body) => (line.current = line.current.then(() => post(body)).then(() => { reload(); setTimeout(reload, 700); return true; }, (e) => { notify(e.message, 'error'); return false; }));
  const submit = async (e) => { e.preventDefault(); const mine = text; if (!mine.trim()) return; setText(''); if (!await send(mine)) setText((now) => now || mine); };
  const signUp = () => run('join', async () => {
    for (const step of ['JOIN', '1', '1', '2', digits(12), `demo${phone.slice(-5)}@upi`, '560034', '2', 'PAY']) { await post(step); reload(); }
    onJoined();
  }, 'Signed up. Cover starts in 24 hours, or use “Skip the wait”.');
  const skip = () => run('skip', () => staff.post('/demo/skip-wait', { phone }), 'Cover has started. Now run a storm in Koramangala from the demo console.');
  const offline = chat.data?.offline;

  return (
    <div className="grid lg:grid-cols-[380px_1fr] gap-6 items-start">
      <div data-tour="chat" className="mx-auto w-full max-w-[380px] rounded-[2rem] border-8 border-gray-800 bg-[#dfe9ee] dark:bg-[#0b1a2e] overflow-hidden flex flex-col h-[640px] shadow-2xl">
        <div className="bg-[#0f2d4a] text-white px-4 py-3 flex items-center gap-3"><div className="w-9 h-9 rounded-full bg-[#0a1a30] flex items-center justify-center"><Mark className="h-6" /></div><div><p className="text-sm font-semibold !text-white">GigKavach</p><p className="text-xs !text-white/80">{telegram ? `Telegram chat with ${name}` : `Chat simulator, as ${name}`}</p></div></div>
        {offline && <p className="bg-gray-800 !text-white text-xs px-4 py-1.5 flex items-center gap-2"><WifiOff className="w-3.5 h-3.5" />This phone is offline</p>}
        <div ref={end} className="flex-1 overflow-y-auto p-3 space-y-3" aria-live="polite"><Loaded from={chat} empty="Type JOIN to sign up, or HELP for commands." isEmpty={(d) => !d.messages.length}>{() => messages.map((m, i) => <Bubble key={m.id} m={m} path={`/chat/${phone}`} last={i === messages.length - 1} onSend={telegram ? null : send} />)}</Loaded></div>
        {telegram ? <p className="p-3 text-xs text-center">This person uses Telegram on their own phone. Their chat is shown here, but only they can type.</p> : <form onSubmit={submit} className="p-2 flex gap-2 bg-[#eef4f6] dark:bg-[#0f2d4a]"><input value={text} onChange={(e) => setText(e.target.value)} maxLength={500} placeholder="Type a message" className="flex-1 min-w-0 px-4 py-2 rounded-full text-sm bg-white dark:!bg-[#17293f] focus:outline-none focus:ring-2 focus:ring-gigkavach-go" /><button type="submit" aria-label="Send" disabled={busy === 'join'} className="w-10 h-10 rounded-full bg-emerald-600 text-white flex items-center justify-center disabled:opacity-50"><Send className="w-4 h-4" /></button></form>}
      </div>
      <div className="space-y-6">
        {!telegram && <Card title="Quick commands"><div className="flex flex-wrap gap-2">{COMMANDS.map((c) => <button key={c} type="button" className="filter-chip inactive !py-1.5" onClick={() => send(c)}>{c}</button>)}</div></Card>}
        <Card title="Try it"><div className="flex flex-wrap gap-3">
          {!telegram && <Button onClick={signUp} busy={busy === 'join'}>Sign up in one click</Button>}
          <Button variant="outline" onClick={skip} busy={busy === 'skip'}>Skip the wait</Button>
          {!telegram && <Button variant={offline ? 'primary' : 'outline'} busy={busy === 'offline'} onClick={() => run('offline', async () => { await staff.put(`/chat/${phone}/offline`, { offline: !offline }); await reload(); })}><WifiOff className="w-4 h-4" />{offline ? 'Put phone back online' : 'Take phone offline'}</Button>}
        </div><ul className="text-sm list-disc pl-5 mt-4 space-y-1 text-gray-600 dark:text-gray-300"><li>One click fills in a made-up ID, UPI ID and Koramangala as the area.</li><li>New cover starts after 24 hours. Admins can skip the wait, also for a phone linked to Telegram.</li><li>While a phone is offline, messages arrive as text messages instead.</li><li>A UPI ID ending in <code>@fail</code> makes payouts fail, to show retries and holds. Send a correct one to fix it.</li></ul></Card>
      </div>
    </div>
  );
}

export default function Simulator() {
  const contacts = useData('/chat/contacts');
  const [open, setOpen] = useState(null);
  const start = () => { const phone = newPhone(); setOpen({ phone, name: pretty(phone) }); };
  return (
    <>
      <PageTitle title="Chat simulator" text="This stands in for WhatsApp and looks the same as the Telegram bot. Messages go through the same sign-up, commands and delivery queue." figure={contacts.data && { shape: 'bubble', value: contacts.data.length, label: 'Everyone you can chat as' }}><Button onClick={start}><Plus className="w-4 h-4" />New worker</Button></PageTitle>
      {open && <Phone key={open.phone} phone={open.phone} name={open.name} telegram={open.telegram} onJoined={contacts.reload} />}
      <Card title={open ? 'Switch to another worker' : 'Chat as an existing worker'}><Loaded from={contacts} empty="No sample workers yet">{(list) => <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2 max-h-80 overflow-y-auto">{list.map((c) => <button key={c.phone} type="button" onClick={() => { setOpen(c); window.scrollTo?.({ top: 0 }); }} className={`text-left p-3 rounded-lg border text-sm ${open?.phone === c.phone ? 'border-gigkavach-go ring-1 ring-gigkavach-go' : 'border-gray-200 dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800'}`}><span className="flex justify-between gap-2 font-medium">{c.name}<Badge>{c.telegram ? 'Telegram' : LANGUAGES[c.language]}</Badge></span><span className="block text-xs mt-1 text-gray-500 dark:text-gray-400">{c.label} · {c.area}</span></button>)}</div>}</Loaded></Card>
    </>
  );
}
