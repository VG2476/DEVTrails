/** The GigKavach symbol: a shield drawn as a G, with the rider's box safe inside. The bot draws the same one in backend/services/chat/brand.py. */
export function Mark({ className = '' }) {
  return (
    <svg data-mark viewBox="0 0 48 54" className={className} aria-hidden="true">
      <path d="M42 11.5Q33 10.7 24 5 15 10.7 6 11.5 4.8 37 24 49 41 38 42.3 27H29" fill="none" stroke="#16be85" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="18.5" y="21" width="12" height="12" rx="2.5" fill="#ff7a3d" />
    </svg>
  );
}
