/** One street, drawn twice from the same shapes: as people see it, and as GigKavach reads it. */
const BUILDINGS = [[0, 150, 170, '#24405f'], [170, 90, 150, '#1c3550'], [320, 190, 190, '#2a4766'], [700, 120, 160, '#1f3a57'], [860, 60, 170, '#264361'], [1030, 170, 170, '#1c3550']];

export function Rider({ seen }) {
  const line = seen ? { fill: 'none', stroke: '#7af0c0', strokeWidth: 3 } : null;
  const f = (fill) => line || { fill };
  return (
    <g transform="translate(520 330)">
      <circle cx="26" cy="142" r="27" {...f('#0a1420')} /><circle cx="172" cy="142" r="27" {...f('#0a1420')} />
      <circle cx="26" cy="142" r="11" {...f('#8fa8bd')} /><circle cx="172" cy="142" r="11" {...f('#8fa8bd')} />
      <path d="M8 118 Q30 92 72 98 L112 108 L134 60 L150 60 L176 124 L158 128 L142 92 L122 130 L60 134 Z" {...f('#e9f0f4')} />
      <path d="M128 52 L156 44 L160 52 L134 62 Z" {...f('#0a1420')} /><circle cx="152" cy="66" r="8" {...f('#ffd28a')} />
      <path d="M62 96 L70 38 Q74 22 92 26 L104 32 L96 94 L112 104 L104 130 L90 128 L94 112 Z" {...f('#16be85')} />
      <path d="M92 38 L122 60 L138 54 L140 62 L120 72 L88 54 Z" {...f('#12a372')} />
      <circle cx="96" cy="8" r="20" {...f('#f6fafc')} /><path d="M98 4 L116 4 L115 14 L99 14 Z" {...f('#0a1420')} />
      <rect x="-14" y="24" width="70" height="66" rx="6" {...f('#ff7a3d')} />{!seen && <path d="M-14 46 H56" stroke="#c9531c" strokeWidth="3" />}
    </g>
  );
}

export function Street({ seen = false }) {
  return (
    <svg viewBox="0 0 1200 620" preserveAspectRatio="xMidYMid slice" className="st-street" aria-hidden="true">
      <rect width="1200" height="620" fill={seen ? '#06202a' : '#3c5a75'} />
      {seen && Array.from({ length: 25 }, (_, i) => <path key={i} d={`M${i * 50} 0V620M0 ${i * 50}H1200`} stroke="#0f4a47" strokeWidth="1" />)}
      {BUILDINGS.map(([x, y, w, fill], b) => (
        <g key={x}>
          <rect x={x} y={y} width={w} height={410 - y} fill={seen ? 'none' : fill} stroke={seen ? '#2f9d83' : 'none'} strokeWidth="2" />
          {Array.from({ length: 12 }, (_, i) => <rect key={i} x={x + 20 + (i % 3) * ((w - 40) / 3)} y={y + 24 + Math.floor(i / 3) * 48} width={(w - 40) / 3 - 14} height="26" fill={seen ? 'none' : (i * 7 + b) % 4 ? '#16293d' : '#f2b66a'} stroke={seen ? '#1d6b60' : 'none'} />)}
        </g>
      ))}
      <path d="M-10 250 Q600 200 1210 250 V290 Q600 240 -10 290 Z" fill={seen ? '#0b3a3a' : '#7d93a6'} />
      {[90, 420, 790, 1110].map((x) => <rect key={x} x={x} y="262" width="34" height="160" fill={seen ? '#0b3a3a' : '#6b8194'} />)}
      <rect y="410" width="1200" height="210" fill={seen ? '#082a30' : '#1a2b3c'} />
      {!seen && <><ellipse cx="330" cy="520" rx="170" ry="17" fill="#4c6c88" opacity=".7" /><ellipse cx="840" cy="566" rx="220" ry="19" fill="#4c6c88" opacity=".7" /></>}
      <path d="M0 500 H1200" stroke={seen ? '#1d6b60' : '#e6edf2'} strokeWidth="5" strokeDasharray="54 40" opacity=".55" />
      <Rider seen={seen} />
      {!seen && Array.from({ length: 90 }, (_, i) => { const x = (i * 137) % 1220; const y = (i * 89) % 600; return <path key={i} d={`M${x} ${y}l-9 40`} stroke="#dce9f2" strokeWidth="2" opacity=".5" />; })}
      {seen && <>
        <ellipse cx="616" cy="430" rx="215" ry="128" fill="#16be85" opacity=".10" stroke="#7af0c0" strokeWidth="3" strokeDasharray="12 9" />
      </>}
    </svg>
  );
}
