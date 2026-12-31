import { useState } from 'react';
import { History, Home, LogOut, MessageSquare, User } from 'lucide-react';
import { Navigate, NavLink, Route, Routes } from 'react-router-dom';
import { worker } from '../../api/client';
import { Mark } from '../../components/common/Mark';
import { Button, Card, Input, Loaded } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { useSession } from '../../hooks/useSession';
import { at } from '../../utils/format';
import { HistoryView, ProfileView, StatusView } from './views';

function CodeLogin() {
  const [phone, setPhone] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    const full = `+91${phone.replace(/\D/g, '').slice(-10)}`;
    try {
      if (sent) await worker.login('/auth/worker/login', { phone: full, code: new FormData(e.target).get('code') });
      else { await worker.post('/auth/worker/code', { phone: full }); setSent(true); }
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  };
  return (
    <div className="max-w-sm mx-auto p-6 pt-16"><Mark className="h-12 mb-4" /><h1 className="text-2xl mb-2">Your GigKavach page</h1><p className="text-sm mb-6">{sent ? 'If this number is registered, a six-digit code is in your chat. It works for two minutes.' : 'Enter the phone number you signed up with.'}</p>
      <form onSubmit={submit} className="space-y-4">
        <label className="block text-sm font-medium">Phone number<Input className="mt-1" inputMode="numeric" required pattern="[0-9 ]{10,12}" title="Ten digits" value={phone} onChange={(e) => setPhone(e.target.value)} disabled={sent} placeholder="10 digits" /></label>
        {sent && <label className="block text-sm font-medium">Code<Input className="mt-1 tracking-widest" name="code" inputMode="numeric" autoComplete="one-time-code" required pattern="[0-9]{6}" title="Six digits" autoFocus /></label>}
        {error && <p role="alert" className="text-sm !text-red-600 dark:!text-red-400">{error}</p>}
        <Button type="submit" busy={busy} className="w-full">{sent ? 'Open my page' : 'Send code'}</Button>
        {sent && <button type="button" className="text-sm text-emerald-700 dark:text-emerald-400 underline" onClick={() => { setSent(false); setError(''); }}>Use another number or get a new code</button>}
      </form></div>
  );
}

function Inbox() {
  const list = useData('/me/messages', { client: worker });
  return <Card title="Messages"><Loaded from={list} empty="No messages yet">{(rows) => <ul className="space-y-3">{rows.map((m, i) => <li key={i} className="text-sm whitespace-pre-wrap border-b border-gray-100 dark:border-gray-700 pb-3"><span className="block text-xs text-gray-500 dark:text-gray-400">{at(m.created_at)}</span>{m.body}</li>)}</ul>}</Loaded></Card>;
}

const TABS = [['/worker/status', 'Today', Home], ['/worker/history', 'Payouts', History], ['/worker/messages', 'Messages', MessageSquare], ['/worker/profile', 'Profile', User]];

export default function WorkerApp() {
  const session = useSession(worker);
  if (!session) return <CodeLogin />;
  return (
    <div className="max-w-lg mx-auto min-h-screen pb-24">
      <header className="flex items-center justify-between p-4"><p className="flex items-center gap-2.5 font-bold !text-gray-900 dark:!text-white"><Mark className="h-7" />Hello, {session.name}</p><button type="button" aria-label="Log out" onClick={() => worker.logout()} className="p-2"><LogOut className="w-5 h-5" /></button></header>
      <main className="px-4 space-y-4"><Routes>
        <Route path="status" element={<StatusView client={worker} canWork />} /><Route path="history" element={<HistoryView client={worker} />} /><Route path="messages" element={<Inbox />} /><Route path="profile" element={<ProfileView client={worker} />} /><Route path="*" element={<Navigate to="/worker/status" replace />} />
      </Routes></main>
      <nav className="fixed bottom-0 inset-x-0 bg-white dark:bg-gigkavach-surface border-t border-gray-200 dark:border-gray-700"><ul className="max-w-lg mx-auto grid grid-cols-4">{TABS.map(([to, label, Icon]) => <li key={to}><NavLink to={to} className={({ isActive }) => `flex flex-col items-center gap-1 py-2.5 text-xs ${isActive ? 'text-emerald-700 dark:text-emerald-400' : 'text-gray-600 dark:text-gray-300'}`}><Icon className="w-5 h-5" aria-hidden />{label}</NavLink></li>)}</ul></nav>
    </div>
  );
}
