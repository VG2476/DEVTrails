const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
const inrExact = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 2 });
const when = (options) => new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', ...options });
const dateTime = when({ day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const dateOnly = when({ day: 'numeric', month: 'short', year: 'numeric' });
const dayMonth = when({ day: 'numeric', month: 'short' });
const timeOnly = when({ hour: 'numeric', minute: '2-digit' });

export const rupees = (n) => inr.format(n || 0);
export const rupeesExact = (n) => inrExact.format(n || 0);
export const number = (n) => new Intl.NumberFormat('en-IN').format(n || 0);
/** Times are always shown in Indian time. */
export const at = (iso) => (iso ? dateTime.format(new Date(iso)) : '–');
export const date = (iso) => (iso ? dateOnly.format(new Date(iso)) : '–');
export const day = (iso) => dayMonth.format(new Date(iso));
export const time = (iso) => timeOnly.format(new Date(iso));
export const initials = (name) => (name || '?').split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
export const titled = (s) => (s ? s[0].toUpperCase() + s.slice(1).replaceAll('_', ' ') : '–');

export const CAUSES = { weather: 'Heavy rain', aqi: 'Air pollution', heat: 'Extreme heat', social: 'Civil disruption', platform: 'Platform outage', data_outage: 'Weather data outage' };
export const PLANS = { basic: 'Shield Basic', plus: 'Shield Plus', pro: 'Shield Pro' };
export const SHIFTS = { morning: 'Morning, 6 AM – 2 PM', day: 'Day, 9 AM – 9 PM', night: 'Night, 6 PM – 2 AM', flexible: 'Flexible' };
export const LANGUAGES = { en: 'English', kn: 'Kannada', hi: 'Hindi', ta: 'Tamil', te: 'Telugu' };
export const PAYOUT = { queued: ['Queued', 'info'], sending: ['Sending', 'info'], retrying: ['Trying again', 'warning'], paid: ['Paid', 'success'], on_hold: ['On hold', 'warning'], lapsed: ['Lapsed', 'danger'], cancelled: ['Cancelled', 'default'] };
export const CLAIM = { open: ['Event in progress', 'info'], approved: ['Approved', 'success'], review: ['In review', 'warning'], blocked: ['Blocked', 'danger'], not_payable: ['Nothing to pay', 'default'] };

export const severity = (score) => (score == null ? ['No data', '#6b7280', 'default'] : score >= 85 ? ['Extreme', '#d03b3b', 'danger'] : score >= 65 ? ['Severe', '#ec835a', 'danger'] : score >= 40 ? ['Moderate', '#fab219', 'warning'] : ['Low', '#0ca30c', 'success']);
