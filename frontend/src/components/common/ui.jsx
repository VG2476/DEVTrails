import { useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Inbox, RefreshCw, X } from 'lucide-react';
import * as m from 'motion/react-m';
import { Link } from 'react-router-dom';
import { ToastContext } from '../../context/live';
import { SkyContext } from '../../context/sky';

const BUTTONS = {
  primary: 'bg-gigkavach-go text-gigkavach-ink hover:bg-[#3ad6a0]',
  secondary: 'bg-gray-200 text-gray-900 hover:bg-gray-300 dark:bg-gray-700 dark:text-gray-100 dark:hover:bg-gray-600',
  outline: 'border border-gray-300 text-gray-900 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-100 dark:hover:bg-gray-800',
  danger: 'bg-red-600 text-white hover:bg-red-700',
};
export function Button({ variant = 'primary', small, busy, className = '', children, ...props }) {
  return (
    <button type="button" {...props} disabled={props.disabled || busy}
      className={`font-semibold rounded-[10px] transition-colors inline-flex items-center justify-center gap-2 whitespace-nowrap disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gigkavach-focus ${small ? 'px-3 py-1.5 text-sm' : 'px-4 py-2 text-sm'} ${BUTTONS[variant]} ${className}`}>
      {busy && <RefreshCw className="w-4 h-4 animate-spin" aria-hidden />}{children}
    </button>
  );
}

const BADGES = {
  default: 'bg-gray-200 text-gray-900 dark:bg-gray-700 dark:text-gray-100', success: 'bg-green-100 text-green-900 dark:bg-green-900 dark:text-green-100',
  warning: 'bg-amber-100 text-amber-900 dark:bg-amber-900 dark:text-amber-100', danger: 'bg-red-100 text-red-900 dark:bg-red-900 dark:text-red-100',
  info: 'bg-blue-100 text-blue-900 dark:bg-blue-900 dark:text-blue-100',
};
export const Badge = ({ kind = 'default', children }) => <span className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap ${BADGES[kind]}`}>{children}</span>;
export const Simulated = ({ when }) => (when ? <Badge kind="info">Simulated</Badge> : null);
export const Card = ({ title, extra, children, className = '' }) => (
  <section className={`card p-5 ${className}`}>
    {(title || extra) && <div className="flex flex-wrap items-center justify-between gap-2 mb-4"><h2 className="text-base font-semibold">{title}</h2>{extra}</div>}
    {children}
  </section>
);
/**
 * The top of every page, standing in front of the sky. figure is the page's main number, which the drops draw:
 * { shape: 'text' | 'ring' | 'line' | 'bubble' | 'mark', value, label, fill, mark, data, storm }.
 */
export function PageTitle({ title, text, figure, children }) {
  const { show, open } = useContext(SkyContext);
  const box = useRef(null); const value = useRef(null); const key = JSON.stringify(figure ?? null);
  useEffect(() => { show?.({ ...JSON.parse(key), page: title, title: box.current, el: value.current }); }, [show, key, title]);
  return (
    <header ref={box} className="sky-title">
      <div className="sky-words"><h1>{title}</h1>{text && <p>{text}</p>}
        {open.length > 0 && <Link className="sky-open" to={`/heatmap?area=${open[0].pincode}`}>Disruption open in {open[0].area}{open.length > 1 && ` and ${open.length - 1} more`}</Link>}
        {children}</div>
      {figure && <p className="sky-figure" data-shape={figure.shape}><strong ref={value} className="sky-value" style={{ '--n': String(figure.value ?? '').length }}>{figure.value}</strong>{figure.label && <span>{figure.label}</span>}</p>}
    </header>
  );
}
/** Numbers that belong together, read along one line. */
export const Stats = ({ children }) => <div className="rail">{children}</div>;
export const Stat = ({ label, value, note, kind }) => (
  <div data-kind={kind}><p className="rail-label">{label}</p><p className="rail-value">{value}</p>{note && <p className="rail-note">{note}</p>}</div>
);
/** Two ways to see the same list. */
export const ViewSwitch = ({ value, onChange, options, label = 'View' }) => (
  <div className="view-switch" role="group" aria-label={label}>{options.map(([id, name]) => <button key={id} type="button" aria-pressed={value === id} onClick={() => onChange(id)}>{name}</button>)}</div>
);

export const Input = ({ className = '', ...props }) => <input {...props} className={`w-full px-3 py-2 text-sm rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 focus:outline-none focus:ring-2 focus:ring-gigkavach-go ${className}`} />;
export const Select = ({ className = '', ...props }) => <select {...props} className={`px-3 py-2 text-sm rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 focus:outline-none focus:ring-2 focus:ring-gigkavach-go ${className}`} />;
export const Field = ({ label, children }) => <label className="block text-sm"><span className="block mb-1 font-medium">{label}</span>{children}</label>;

export const Empty = ({ children }) => <div className="py-10 text-center text-sm text-gray-500 dark:text-gray-400"><Inbox className="w-8 h-8 mx-auto mb-2 opacity-50" aria-hidden />{children}</div>;
/** Every page uses this for its three states: loading, error with a retry, and empty. */
export function Loaded({ from, empty, isEmpty = (d) => Array.isArray(d) && d.length === 0, children }) {
  if (from.loading) return <div className="space-y-3 py-2" role="status" aria-label="Loading">{[1, 2, 3].map((i) => <div key={i} className="h-10 rounded-lg bg-gray-200 dark:bg-gray-700/50 animate-pulse" />)}</div>;
  if (from.data == null && from.error) return (
    <div className="py-8 text-center">
      <AlertTriangle className="w-8 h-8 mx-auto mb-2 text-gigkavach-amber" aria-hidden />
      <p className="text-sm mb-3">{from.error.message}</p>
      <Button variant="outline" small onClick={from.reload}><RefreshCw className="w-4 h-4" />Try again</Button>
    </div>
  );
  if (from.data == null) return null;
  if (empty && isEmpty(from.data)) return <Empty>{empty}</Empty>;
  return children(from.data);
}

export const Table = ({ head, children }) => (
  <div className="overflow-x-auto -mx-5 px-5">
    <table className="w-full text-sm text-left">
      <thead><tr className="border-b border-gray-200 dark:border-gray-700">{head.map((h) => <th key={h} className="py-2 pr-4 text-xs font-semibold text-gray-500 dark:text-gray-400 whitespace-nowrap">{h}</th>)}</tr></thead>
      <tbody className="divide-y divide-gray-100 dark:divide-gray-700/60">{children}</tbody>
    </table>
  </div>
);
export const Cell = ({ children, className = '' }) => <td className={`py-2.5 pr-4 align-middle ${className}`}>{children}</td>;
export function Pager({ data, onPage }) {
  const pages = Math.max(1, Math.ceil(data.total / data.size));
  return (
    <div className="flex items-center justify-between mt-4 text-sm">
      <span className="text-gray-500 dark:text-gray-400">{data.total} in total</span>
      <div className="flex items-center gap-2">
        <Button variant="outline" small disabled={data.page <= 1} onClick={() => onPage(data.page - 1)}>Previous</Button>
        <span>{data.page} of {pages}</span>
        <Button variant="outline" small disabled={data.page >= pages} onClick={() => onPage(data.page + 1)}>Next</Button>
      </div>
    </div>
  );
}
export const Tabs = ({ value, onChange, options }) => { const own = useId(); return (
  <div className="tabs flex flex-wrap gap-2" role="tablist">{options.map(([id, label]) => (
    <button key={id} type="button" role="tab" aria-selected={value === id} onClick={() => onChange(id)} className={`filter-chip ${value === id ? 'active' : 'inactive'}`}>{value === id && <m.span layoutId={own} className="tabs-now" transition={{ type: 'spring', stiffness: 520, damping: 42 }} />}<span>{label}</span></button>))}
  </div>
); };
export const Facts = ({ rows }) => (
  <dl className="text-sm divide-y divide-gray-100 dark:divide-gray-700/60">{rows.filter(Boolean).map(([k, v]) => <div key={k} className="flex justify-between gap-4 py-2"><dt className="text-gray-500 dark:text-gray-400">{k}</dt><dd className="text-right font-medium">{v}</dd></div>)}</dl>
);

export function Drawer({ title, onClose, className = '', children }) {
  const panel = useRef(null);
  useEffect(() => {
    const before = document.activeElement;
    panel.current?.focus();
    const key = (e) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('keydown', key); before?.focus?.(); };
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-[1000] !m-0">
      <div className="drawer-overlay absolute inset-0 bg-black/50" onClick={onClose} />
      <div ref={panel} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} className={`${className} drawer absolute right-0 top-0 h-full w-full max-w-xl overflow-y-auto bg-white dark:bg-gigkavach-surface shadow-2xl p-6 outline-none`}>
        <div className="flex items-center justify-between mb-5"><h2 className="text-xl">{title}</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700"><X className="w-5 h-5" /></button></div>
        {children}
      </div>
    </div>
  );
}

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const notify = useCallback((text, kind = 'success') => {
    const id = Math.random();
    setItems((all) => [...all.slice(-2), { id, text, kind }]);
    setTimeout(() => setItems((all) => all.filter((t) => t.id !== id)), kind === 'error' ? 7000 : 4000);
  }, []);
  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div className="fixed bottom-4 right-4 z-[1100] space-y-2 max-w-sm" aria-live="polite">{items.map((t) => (
        <div key={t.id} className={`flex items-start gap-2 px-4 py-3 rounded-lg shadow-lg text-sm text-white ${t.kind === 'error' ? 'bg-red-700' : 'bg-green-700'}`}>
          {t.kind === 'error' ? <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" /> : <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />}{t.text}
        </div>))}
      </div>
    </ToastContext.Provider>
  );
}
