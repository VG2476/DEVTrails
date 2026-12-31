import { useEffect, useRef } from 'react';
import { useCursorOn } from './choice';
import './cursor.css';
import { startCursor } from './engine';

function Halo() {
  const el = useRef(null); useEffect(() => startCursor(el.current), []);
  return (
    <div ref={el} className="cur" popover="manual" aria-hidden="true">
      <div className="cur-halo" data-mode="free"><i className="cur-ring" /><i className="cur-corners" /><i className="cur-cross" /><i className="cur-ways"><b /><b /><b /><b /></i></div>
      <i className="cur-ripple" /><span className="cur-tag" />
    </div>
  );
}

/** The halo around the pointer, for a mouse or trackpad only. Without it, or if it fails, the normal cursor stays. */
export const Cursor = () => (useCursorOn() ? <Halo /> : null);
