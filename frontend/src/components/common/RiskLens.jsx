import { useEffect, useRef } from 'react';
import { clamp } from '../../story/timeline';
import { severity } from '../../utils/format';

/** The map as GigKavach reads it: risk glowing around each area. Shown in a lens under the pointer, or everywhere. */
export function RiskLens({ map, zones, mode }) {
  const layer = useRef(null); const sheet = useRef(null);
  useEffect(() => {
    const box = layer.current; const canvas = sheet.current; if (mode === 'off') return undefined;
    const draw = () => {
      const x = canvas.getContext('2d'); if (!x) return;
      const k = Math.min(2, window.devicePixelRatio || 1); const w = box.clientWidth; const h = box.clientHeight; canvas.width = w * k; canvas.height = h * k; x.scale(k, k);
      x.fillStyle = 'rgba(6,32,42,.88)'; x.fillRect(0, 0, w, h);
      x.strokeStyle = '#0f4a47'; x.beginPath(); for (let i = 40; i < Math.max(w, h); i += 40) { x.moveTo(i, 0); x.lineTo(i, h); x.moveTo(0, i); x.lineTo(w, i); } x.stroke();
      const spots = zones.map((z) => ({ z, ...map.latLngToContainerPoint([z.lat, z.lng]) })).sort((a, b) => (b.z.score ?? -1) - (a.z.score ?? -1));
      for (const { z, x: a, y: b } of spots) { const r = 34 + (z.score ?? 0) * 0.9; const glow = x.createRadialGradient(a, b, 0, a, b, r); const c = severity(z.score)[1]; glow.addColorStop(0, `${c}d0`); glow.addColorStop(0.45, `${c}48`); glow.addColorStop(1, `${c}00`); x.fillStyle = glow; x.fillRect(a - r, b - r, r * 2, r * 2); }
      x.font = '600 14px "Anek Latin", sans-serif'; x.textBaseline = 'middle';
      const used = [];
      for (const { z, x: a, y: b } of spots) { x.fillStyle = severity(z.score)[1]; x.beginPath(); x.arc(a, b, 5, 0, 7); x.fill(); }
      for (const { z, x: a, y: b } of spots) {
        const words = `${z.area}  ${z.score ?? '–'}`; const wide = x.measureText(words).width + 18; const r = { a: a + 11, b: b - 13, c: a + 11 + wide, d: b + 13 };
        if (used.some((u) => r.a < u.c && r.c > u.a && r.b < u.d && r.d > u.b)) continue; // the highest score wins where names would collide
        used.push(r); x.fillStyle = '#071525'; x.beginPath(); x.roundRect(r.a, r.b, wide, 26, 7); x.fill(); x.fillStyle = '#fff'; x.fillText(words, r.a + 9, b + 1);
      }
    };
    const put = (a, b) => { box.style.setProperty('--x', `${a}px`); box.style.setProperty('--y', `${b}px`); };
    const follow = (e) => { const r = box.getBoundingClientRect(); put(clamp(e.clientX - r.left, 0, r.width), clamp(e.clientY - r.top, 0, r.height)); };
    put(box.clientWidth * 0.5, box.clientHeight * 0.62); draw(); map.on('move zoom resize', draw);
    const host = box.parentElement; host.addEventListener('pointermove', follow); host.addEventListener('pointerdown', follow);
    return () => { map.off?.('move zoom resize', draw); host.removeEventListener('pointermove', follow); host.removeEventListener('pointerdown', follow); };
  }, [map, zones, mode]);
  return <div ref={layer} className="risk" data-mode={mode} hidden={mode === 'off'} aria-hidden="true"><canvas ref={sheet} /><span className="risk-ring" /></div>;
}
