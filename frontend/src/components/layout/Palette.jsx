import { useCallback, useEffect, useRef, useState } from 'react';
import { Compass, MapPin, Moon, MousePointer2, PanelLeft, Search, Sun, User, Wallet } from 'lucide-react';
import { AnimatePresence } from 'motion/react';
import * as m from 'motion/react-m';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import { useData } from '../../hooks/useData';
import { setDark, useDark } from '../../hooks/useDark';
import { setPlainCursor, useCursorFits, useCursorOn } from '../cursor/choice';
import { rupees } from '../../utils/format';
import { GROUPS } from './pages';

const has = (text, words) => words.every((w) => text.toLowerCase().includes(w));

function Box({ onClose, onFold, onTour }) {
  const [text, setText] = useState(''); const [query, setQuery] = useState(''); const [at, setAt] = useState(0);
  const go = useNavigate(); const dark = useDark(); const fits = useCursorFits(); const fancy = useCursorOn(); const list = useRef(null);
  useEffect(() => { const t = setTimeout(() => setQuery(text.trim()), 250); return () => clearTimeout(t); }, [text]);
  const wanted = text.trim().length > 1; const settled = wanted && query === text.trim();
  const found = useData(settled ? `/search?q=${encodeURIComponent(query)}` : null, { every: 1e8 });
  const words = text.trim().toLowerCase().split(/\s+/).filter(Boolean); const to = (path) => () => go(path);

  const groups = [
    ...GROUPS.map(([group, pages]) => [group, pages.filter(([, name, , what]) => has(`${name} ${what}`, words)).map(([path, name, Icon, what]) => ({ id: path, name, what, Icon, run: to(path) }))]),
    ['Actions', [
      { id: 'dark', name: dark ? 'Use light colours' : 'Use dark colours', what: 'Change the look', Icon: dark ? Sun : Moon, run: () => setDark(!dark) },
      { id: 'fold', name: 'Fold or unfold the menu', what: 'More room for the page', Icon: PanelLeft, run: onFold },
      { id: 'tour', name: 'Take the tour', what: 'See how it all works in a minute', Icon: Compass, run: onTour },
      ...(fits ? [{ id: 'cursor', name: fancy ? 'Use the plain cursor' : 'Use the GigKavach cursor', what: 'Change the pointer', Icon: MousePointer2, run: () => setPlainCursor(fancy) }] : []),
    ].filter((a) => has(`${a.name} ${a.what}`, words))],
    ['Workers', (found.data?.workers || []).map((w) => ({ id: w.id, name: w.name, what: `${w.phone}, ${w.area}, ${w.city}`, Icon: User, run: to(`/workers?open=${w.id}`) }))],
    ['Areas', (found.data?.zones || []).map((z) => ({ id: z.pincode, name: z.area, what: `${z.pincode}, ${z.city}`, Icon: MapPin, run: to(`/heatmap?area=${z.pincode}`) }))],
    ['Payouts', (found.data?.payouts || []).map((p) => ({ id: p.id, name: `${rupees(p.amount)} to ${p.name}`, what: p.gateway_ref, Icon: Wallet, run: to(`/payouts?q=${p.gateway_ref}`) }))],
  ].filter(([, items]) => items.length);
  const all = groups.flatMap(([, items]) => items); const now = Math.min(at, Math.max(0, all.length - 1));
  const choose = (item) => { if (!item) return; onClose(); item.run(); };
  const keys = (e) => {
    const next = { ArrowDown: now + 1, ArrowUp: now - 1 }[e.key];
    if (next !== undefined && all.length) { e.preventDefault(); const i = (next + all.length) % all.length; setAt(i); list.current?.querySelectorAll('[role=option]')[i]?.scrollIntoView?.({ block: 'nearest' }); }
    if (e.key === 'Enter') { e.preventDefault(); choose(all[now]); }
    if (e.key === 'Tab') e.preventDefault(); // the arrows move through the list; nothing else here takes focus
  };
  return (
    <m.div className="palette" role="dialog" aria-modal="true" aria-label="Search or jump to" initial={{ opacity: 0, y: -10, scale: 0.985 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6, scale: 0.99 }} transition={{ duration: 0.16 }}>
      <div className="palette-ask"><Search aria-hidden /><input autoFocus value={text} onChange={(e) => { setText(e.target.value); setAt(0); }} onKeyDown={keys} role="combobox" aria-expanded="true" aria-controls="palette-list" aria-activedescendant={all[now] ? `palette-${now}` : undefined} aria-label="Search workers, areas, payments and pages" placeholder="A page, a worker, an area, a payment" /><kbd>esc</kbd></div>
      <div ref={list} id="palette-list" role="listbox" aria-label="Results" className="palette-list">
        {groups.map(([title, items]) => <div key={title} role="group" aria-label={title}><p aria-hidden="true">{title}</p>{items.map((item) => { const i = all.indexOf(item); return (
          <button key={item.id} id={`palette-${i}`} type="button" role="option" aria-selected={i === now} tabIndex={-1} onPointerMove={() => setAt(i)} onClick={() => choose(item)}><item.Icon aria-hidden /><span>{item.name}</span><small>{item.what}</small></button>); })}</div>)}
      </div>
      <p className="palette-state" role="status">{found.error ? found.error.message : wanted && (!settled || found.loading) ? 'Searching' : all.length ? 'Arrows to move, Enter to open' : 'Nothing found'}</p>
    </m.div>
  );
}

/** Ctrl K or ⌘ K from anywhere: every page, action, worker, area and payment. */
export function Palette({ onFold, onTour }) {
  const [open, setOpen] = useState(false); const opener = useRef(null); const isOpen = useRef(false);
  const show = useCallback(() => { opener.current = document.activeElement; isOpen.current = true; setOpen(true); }, []);
  const close = useCallback(() => { isOpen.current = false; setOpen(false); opener.current?.focus?.(); }, []);
  useEffect(() => {
    const key = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); if (isOpen.current) close(); else show(); }
      if (e.key === 'Escape' && isOpen.current) { e.stopPropagation(); close(); }
    };
    document.addEventListener('keydown', key, true); return () => document.removeEventListener('keydown', key, true);
  }, [show, close]);
  return (
    <>
      <button type="button" className="palette-open" onClick={show} aria-label="Search or jump to" aria-keyshortcuts="Meta+K Control+K"><Search aria-hidden /><span>Search or jump to</span><kbd>{/Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'}</kbd></button>
      {/* The top bar sits below an open panel, so the box stands outside it. */}
      {createPortal(<AnimatePresence>{open && <m.div className="palette-back" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.14 }} onPointerDown={(e) => e.target === e.currentTarget && close()}><Box onClose={close} onFold={onFold} onTour={onTour} /></m.div>}</AnimatePresence>, document.body)}
    </>
  );
}
