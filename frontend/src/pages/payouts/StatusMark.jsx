const DRAW = { paid: 'm15 24.500 6.500 6.500L34 18', queued: 'M24 15v10l6 4', sending: 'm15 24 18-8-7 18-3-8Z', retrying: 'M33 20a10 10 0 1 0 .5 7M33.500 14v6.500H27', on_hold: 'M20 17v14M28 17v14', lapsed: 'm17 17 14 14M31 17 17 31', cancelled: 'M16 24h16' };
/** A payout's status as a small sign that draws itself. It always stands beside the words. */
export const StatusMark = ({ status }) => <svg className="status-mark" data-status={status} viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="20" pathLength="1" /><path d={DRAW[status] || DRAW.queued} pathLength="1" /></svg>;
