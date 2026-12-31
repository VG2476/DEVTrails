import { Link } from 'react-router-dom';
import { useView } from '../../hooks/useView';
import { DragBoard } from './DragBoard';
import { Table, ViewSwitch } from './ui';

const STEP = { x: 276, y: 188 }; const ENOUGH = 8; // fewer cards than this would repeat on a board without edges
const columns = (n) => [5, 4, 3].find((c) => n % c === 0) || (n > 12 ? 5 : 4);

function Tile({ card: c, copy }) {
  const inside = <><span><strong>{c.title}</strong><span>{c.sub}</span></span>{c.tags && <span className="person-tags">{c.tags}</span>}{c.note && <span className="person-note">{c.note}</span>}<span className="person-foot"><span>{c.foot}</span>{c.value != null && <b>{c.value}</b>}</span>{!c.onOpen && c.action}</>;
  const same = { className: 'person', 'data-tone': c.tone, tabIndex: copy ? -1 : undefined };
  if (c.to) return <Link {...same} to={c.to} draggable={false}>{inside}</Link>;
  if (c.onOpen) { const main = <button {...same} type="button" onClick={(e) => c.onOpen(e.currentTarget.getBoundingClientRect())}>{inside}</button>;
    return c.action ? <div className="relative">{main}<span className="person-act">{c.action(same.tabIndex)}</span></div> : main; }
  return <div className="person" data-tone={c.tone}>{inside}</div>;
}

/**
 * One list, seen as a board of cards first or as a table. The choice is remembered under name.
 * card(item) gives { title, sub, tags, note, foot, value, tone, and one of to, onOpen or action }. Beside onOpen, action is a function of the tabIndex to use. board replaces the cards.
 * up: the switch stands beside the title of the card around it.
 */
export function BoardList({ name, label, items, id = (x) => x.id, head, row, card, board, extra, up }) {
  const [view, setView] = useView(name, 'board');
  const cards = () => { const roll = items.length >= ENOUGH && (card(items[0]).onOpen || !card(items[0]).action);
    return roll ? <div className="people"><DragBoard items={items} id={id} columns={columns(items.length)} step={STEP} label={`${label}. Drag, or use the arrow keys, to move the board`}>{(item, copy) => <Tile card={card(item)} copy={copy} />}</DragBoard></div>
      : <ul className="cards">{items.map((item) => <li key={id(item)}><Tile card={card(item)} /></li>)}</ul>; };
  return (
    <>
      <div className="records-top" data-up={up || undefined}><div>{extra}</div><ViewSwitch label={`${label} as`} value={view} onChange={setView} options={[['board', 'Board'], ['table', 'Table']]} /></div>
      {view === 'table' ? <Table head={head}>{items.map(row)}</Table> : board ? board(items) : cards()}
    </>
  );
}
