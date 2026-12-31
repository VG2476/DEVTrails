import { useEffect, useId, useRef, useState } from 'react';
import { Maximize2, Minimize2 } from 'lucide-react';
import { Button } from './ui';

/** A chart on its own surface. It can be read as a table, and opened over the whole window without losing its state. */
export function Panel({ title, note, extra, table, kpi, className = '', children }) {
  const [asTable, setAsTable] = useState(false); const [full, setFull] = useState(false); const [kept, setKept] = useState(0); const box = useRef(null); const button = useRef(null); const id = useId();
  const open = () => { setKept(box.current.offsetHeight); setFull(true); };
  useEffect(() => {
    if (!full) return undefined; const el = box.current; const from = el.parentElement.getBoundingClientRect(); const back = button.current;
    // The browser's top layer puts it above everything while it stays where it is in the page.
    if (el.showPopover) { el.setAttribute('popover', 'manual'); el.showPopover(); }
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) el.animate([{ clipPath: `inset(${Math.max(0, from.top)}px ${Math.max(0, window.innerWidth - from.right)}px ${Math.max(0, window.innerHeight - from.bottom)}px ${Math.max(0, from.left)}px round 18px)` }, { clipPath: 'inset(0 round 0)' }], { duration: 320, easing: 'cubic-bezier(.3,.7,.2,1)' });
    const before = document.documentElement.style.overflow; document.documentElement.style.overflow = 'hidden'; back.focus();
    const key = (e) => {
      if (e.key === 'Escape') setFull(false); if (e.key !== 'Tab') return;
      const all = [...el.querySelectorAll('button:not(:disabled), a[href], [tabindex="0"]')]; const edge = e.shiftKey ? all[0] : all.at(-1);
      if (document.activeElement === edge || !el.contains(document.activeElement)) { e.preventDefault(); (e.shiftKey ? all.at(-1) : all[0]).focus(); }
    };
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('keydown', key); document.documentElement.style.overflow = before; if (el.hidePopover) { el.hidePopover(); el.removeAttribute('popover'); } back.focus(); };
  }, [full]);
  const name = typeof title === 'string' ? title : '';
  return (
    <div className={`panel-place ${className}`} data-kpi={kpi} style={full ? { minHeight: kept } : undefined}>
      <section ref={box} className="tile panel" data-full={full || undefined} role={full ? 'dialog' : undefined} aria-modal={full || undefined} aria-labelledby={id}>
        <header className="panel-top"><div><h2 id={id}>{title}</h2>{note && <p>{note}</p>}</div>{extra}
          <button ref={button} type="button" className="panel-full" aria-label={full ? `Close ${name}` : `Open ${name} in full`} onClick={() => (full ? setFull(false) : open())}>{full ? <Minimize2 aria-hidden /> : <Maximize2 aria-hidden />}</button></header>
        <div className="panel-body">{asTable ? <div className="panel-table"><table><thead><tr>{table.head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead><tbody>{table.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div> : children}</div>
        {table && <footer className="panel-foot"><Button variant="outline" small className="!px-2 !py-0.5 !text-xs" onClick={() => setAsTable(!asTable)}>{asTable ? 'Show chart' : 'Show table'}</Button></footer>}
      </section>
    </div>
  );
}
