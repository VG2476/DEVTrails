import { Link } from 'react-router-dom';
import { DragBoard } from '../components/common/DragBoard';

const TILES = [
  ['/dashboard', 'Dashboard', 'Who is covered, what is paid', 'dashboard'], ['/heatmap', 'Heatmap', 'Every area’s score on a map', 'heatmap'], ['/demo', 'Demo console', 'Start a storm and watch it pay', 'demo'],
  ['/simulator', 'Chat simulator', 'Sign up as a rider', 'simulator'], ['/payouts', 'Payouts', 'Each payment and its history', 'payouts'], ['/fraud', 'Claims and fraud', 'What was flagged, and why', 'fraud'],
  ['/analytics', 'Analytics', 'Premiums against payouts', 'analytics'], ['/workers', 'Workers', 'Plans, areas and trust', 'workers'], ['/settings', 'Settings', 'Prices, rules and system health', 'settings'],
];
const shots = import.meta.glob('./pages/*.webp', { eager: true, query: '?url', import: 'default' }); // the build names each picture after its content, so nobody is shown an old copy
const STEP = { x: 392, y: 322 };

export function Board() {
  return (
    <>
      <div className="st-look-head"><div><h2>Look around</h2><p>Swipe or drag the board, or use the arrow keys, then open a page.</p></div>
        <div className="st-look-do"><Link to="/dashboard" className="st-button">Open the app</Link></div></div>
      {/* Up goes back to the story; the board repeats, so nothing is out of reach. */}
      <DragBoard items={TILES} id={([to]) => to} columns={3} step={STEP} drift upLeaves label="Pages. Drag, or use the arrow keys, to move the board. Up goes back">{([to, name, what, shot]) => (
        <Link to={to} draggable={false} className="st-tile" tabIndex={-1}><img src={shots[`./pages/${shot}.webp`]} alt="" loading="lazy" draggable={false} /><strong>{name}</strong><span>{what}</span></Link>)}</DragBoard>
      <nav className="st-list" aria-label="All pages"><ul>{TILES.map(([to, name]) => <li key={to}><Link to={to}>{name}</Link></li>)}</ul></nav>
    </>
  );
}
