/** Digits that roll to their new value, like a meter. The number itself is plain text for everyone who doesn't watch it roll. */
export function Odometer({ children: text }) {
  const all = [...String(text)];
  return <span className="odometer"><span className="sr-only">{text}</span><span aria-hidden="true">{all.map((c, i) => (/\d/.test(c) ? <i key={all.length - i} className="odo-digit" style={{ '--d': c }} /> : <i key={all.length - i} className="odo-mark" data-c={c} />))}</span></span>;
}
