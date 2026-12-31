import { AnimatePresence } from 'motion/react';
import * as m from 'motion/react-m';
import { everyStep } from '../common/series';
import { factsFor } from './facts';

/** Payouts for each of the last 28 days, as a small line. */
function Spark({ trend }) {
  const days = everyStep(trend.map((t) => ({ at: t.day, premiums: t.premiums, payouts: t.payouts })), 1); const top = Math.max(...days.map((d) => d.payouts)); if (days.length < 2 || !top) return null;
  const line = days.map((d, i) => `${((i / (days.length - 1)) * 200).toFixed(1)} ${(38 - (d.payouts / top) * 34).toFixed(1)}`).join('L');
  return <svg className="peek-spark" viewBox="0 0 200 42" preserveAspectRatio="none"><path d={`M${line}L200 42L0 42Z`} /><path d={`M${line}`} pathLength="1" /></svg>;
}

/** A short look at a page before opening it. Its words are also the link's description, so it is hidden from screen readers. */
export function Peek({ at, page, data, onEnter, onLeave }) {
  const facts = page ? factsFor(page[0], data) : [];
  return (
    <AnimatePresence>{at && page && (
      <m.div className="peek" aria-hidden="true" onPointerEnter={onEnter} onPointerLeave={onLeave} initial={{ opacity: 0, x: -8, scale: 0.97, y: at.y }} animate={{ opacity: 1, x: 0, scale: 1, y: at.y }} exit={{ opacity: 0, x: -6, transition: { duration: 0.12 } }} transition={{ type: 'spring', stiffness: 520, damping: 40 }}>
        <div key={page[0]} className="peek-in"><strong>{page[1]}</strong><p>{page[3]}</p>
          {facts.length > 0 && <dl>{facts.map(([value, words, alert]) => <div key={words} data-alert={(alert && value > 0) || undefined}><dt>{value}</dt><dd>{words}</dd></div>)}</dl>}
          {page[0] === '/analytics' && data && <Spark trend={data.trend} />}</div>
      </m.div>)}</AnimatePresence>
  );
}
