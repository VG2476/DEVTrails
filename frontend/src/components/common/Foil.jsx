import { useRef } from 'react';
import { clamp } from '../../story/timeline';
import { Mark } from './Mark';
import './foil.css';

/** A rider's membership card. Its foil catches the light where the pointer is, and dearer plans shine more. */
export function Foil({ plan, name, title = `Shield ${plan}`, pct, note = 'of daily earnings protected' }) {
  const card = useRef(null);
  const tilt = (e) => { const r = card.current.getBoundingClientRect(); const s = card.current.style; s.setProperty('--mx', clamp((e.clientX - r.left) / r.width)); s.setProperty('--my', clamp((e.clientY - r.top) / r.height)); };
  return (
    <div className="st-foil-space" onPointerMove={tilt}>
      <div ref={card} className="st-foil" data-plan={plan}>
        <div className="st-foil-sheen" /><div className="st-foil-lines" />
        <div className="st-foil-top"><Mark />GigKavach</div>
        <div><span className="st-foil-name">{name}</span><span>{title}</span></div>
        <div className="st-foil-pct"><strong>{pct}%</strong><span>{note}</span></div>
      </div>
    </div>
  );
}
