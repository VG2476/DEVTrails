import { number, rupees } from '../../utils/format';

const facts = {
  '/dashboard': (d) => [[number(d.active_workers), 'workers covered'], [rupees(d.today.payouts), 'paid today']],
  '/heatmap': (d) => [[d.open_events, d.open_events === 1 ? 'disruption open' : 'disruptions open', true]],
  '/fraud': (d) => [[d.in_review, d.in_review === 1 ? 'claim to review' : 'claims to review', true], [d.open_appeals, d.open_appeals === 1 ? 'open appeal' : 'open appeals', true]],
  '/payouts': (d) => [[number(d.today.count), 'paid today'], [d.waiting, 'on the way'], [d.on_hold, 'on hold', true]],
  '/analytics': (d) => [[rupees(d.last_28_days.premiums), 'premiums in 28 days'], [rupees(d.last_28_days.payouts), 'paid out in 28 days']],
  '/workers': (d) => [[number(d.active_workers), 'covered now']],
};
/** What the dashboard's numbers say about one page: [value, words, needs a person]. Nothing until they have loaded. */
export const factsFor = (path, d) => (d && facts[path] ? facts[path](d) : []);
/** The counter beside a page: only things that wait for a person or are happening now. */
export const waiting = (path, d) => factsFor(path, d).reduce((n, [value, , alert]) => n + (alert ? value : 0), 0);
