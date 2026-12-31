import { useCallback, useEffect, useRef, useState } from 'react';
import { BookOpen, Compass, LogOut, PanelLeft, X } from 'lucide-react';
import { useReducedMotion } from 'motion/react';
import * as m from 'motion/react-m';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useOverview } from '../../context/overview';
import { useLiquid, useMagnet } from '../../hooks/useDock';
import { titled } from '../../utils/format';
import { Mark } from '../common/Mark';
import { Odometer } from '../common/Odometer';
import { factsFor, waiting } from './facts';
import { GROUPS } from './pages';
import { Peek } from './Peek';

const PAGES = GROUPS.flatMap(([, pages]) => pages); const ORDER = Object.fromEntries(PAGES.map(([to], i) => [to, i]));

/** Which page is being previewed. It waits a little before the first one, then follows the pointer at once. */
function usePeek(wait) {
  const [at, setAt] = useState(null); const timer = useRef(0); const open = Boolean(at);
  const later = useCallback((next, ms) => { clearTimeout(timer.current); timer.current = setTimeout(() => setAt(next), ms); }, []);
  const show = (el, ms) => { const r = el.getBoundingClientRect(); later({ to: el.dataset.page, y: Math.max(8, Math.min(r.top - 12, window.innerHeight - 190)) }, open ? 40 : ms); };
  const hide = useCallback((ms = 160) => later(null, ms), [later]);
  useEffect(() => () => clearTimeout(timer.current), []);
  useEffect(() => { if (!open) return undefined; const key = (e) => e.key === 'Escape' && hide(0); document.addEventListener('keydown', key); return () => document.removeEventListener('keydown', key); }, [open, hide]);
  const page = (e) => e.target.closest?.('[data-page]');
  return { at, keep: () => clearTimeout(timer.current), hide, on: {
    onPointerOver: (e) => { if (e.pointerType === 'mouse' && page(e)) show(page(e), wait); }, onPointerLeave: () => hide(), onClick: () => hide(0),
    onFocus: (e) => { if (page(e)?.matches(':focus-visible')) show(page(e), 0); }, onBlur: () => hide(),
  } };
}

/** Folded, it keeps only the icons; the names stay for screen readers and in the previews. */
export function Sidebar({ user, isOpen, folded, onFold, onClose, onLogout, onTour }) {
  const { data } = useOverview(); const { pathname } = useLocation(); const calm = useReducedMotion(); const nav = useRef(null); const drop = useRef(null); const shut = useRef(null);
  const peek = usePeek(folded ? 90 : 550); const magnet = useMagnet(); useLiquid(nav, drop, pathname);
  useEffect(() => {
    if (!isOpen) return undefined; const before = document.activeElement; shut.current?.focus();
    const key = (e) => e.key === 'Escape' && onClose(); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('keydown', key); before?.focus?.(); };
  }, [isOpen, onClose]);
  return (
    <>
      {isOpen && <div className="fixed inset-0 bg-black/60 z-[900] lg:hidden" onClick={onClose} />}
      <m.aside className="side" data-open={isOpen || undefined} data-folded={folded || undefined} initial={false} animate={{ '--dock': folded ? '76px' : '256px' }} transition={calm ? { duration: 0 } : { type: 'spring', stiffness: 330, damping: 34 }} {...magnet}>
        <div className="side-brand"><Mark className="h-9 shrink-0" /><div className="side-name"><p className="text-lg leading-tight font-bold !text-white">GigKavach</p><p className="text-xs !text-gray-300">Operations</p></div>
          <button ref={shut} type="button" aria-label="Close menu" onClick={onClose} className="lg:hidden ml-auto p-1 rounded hover:bg-white/10"><X className="w-5 h-5" /></button></div>
        <nav ref={nav} aria-label="Pages" {...peek.on}><span ref={drop} className="side-now" aria-hidden="true" />
          {GROUPS.map(([group, pages]) => <div key={group} className="side-group"><p id={`side-${group}`}><span>{group}</span></p><ul aria-labelledby={`side-${group}`}>{pages.map(([to, label, Icon, what]) => {
            const facts = factsFor(to, data); const n = waiting(to, data); return (
              <li key={to}><NavLink to={to} onClick={onClose} data-page={to} aria-label={label} aria-describedby={`about-${to.slice(1)}`} className="side-link" style={{ '--i': ORDER[to] }}>
                <Icon aria-hidden /><span className="side-name">{label}</span>{n > 0 && <span className="side-count" aria-hidden="true"><Odometer>{n}</Odometer></span>}</NavLink>
                <span id={`about-${to.slice(1)}`} hidden>{what}{facts.length > 0 && `. ${facts.map(([value, words]) => `${value} ${words}`).join(', ')}`}</span></li>); })}</ul></div>)}
        </nav>
        <div className="side-foot">
          <button type="button" onClick={onFold} aria-label={folded ? 'Unfold the menu' : 'Fold the menu'} title={folded ? 'Unfold the menu' : undefined} className="side-link side-fold"><PanelLeft aria-hidden /><span className="side-name">Fold the menu</span></button>
          <button type="button" onClick={() => { onClose(); onTour(); }} aria-label="Take the tour" title={folded ? 'Take the tour' : undefined} className="side-link"><Compass aria-hidden /><span className="side-name">Take the tour</span></button>
          <Link to="/" aria-label="How GigKavach works" title={folded ? 'How GigKavach works' : undefined} className="side-link"><BookOpen aria-hidden /><span className="side-name">How GigKavach works</span></Link>
          <div className="side-me"><div className="side-face" aria-hidden="true">{user.name[0]}</div>
            <div className="side-name"><p className="text-sm font-semibold truncate !text-white">{user.name}</p>{user.role !== user.name.toLowerCase() && <p className="text-xs !text-gray-300">{user.role === 'demo' ? 'Demo visitor' : titled(user.role)}</p>}</div>
            <button type="button" onClick={onLogout} aria-label="Log out" title="Log out"><LogOut aria-hidden /></button></div>
        </div>
      </m.aside>
      <Peek at={peek.at} page={PAGES[ORDER[peek.at?.to]]} data={data} onEnter={peek.keep} onLeave={() => peek.hide()} />
    </>
  );
}
