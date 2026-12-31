import { lazy, Suspense, useCallback, useRef, useState } from 'react';
import { Guard } from '../common/Guard';
import { Button } from '../common/ui';
import './tour.css';

const Tour = lazy(() => import('./Tour'));

/** The tour is offered once. After that it starts only from the menu or the command palette. */
export function useTour() {
  const [state, setState] = useState(() => (localStorage.getItem('gk.tour') ? 'off' : 'offer')); const opener = useRef(null);
  const end = useCallback(() => { localStorage.setItem('gk.tour', 'seen'); setState('off'); opener.current?.focus?.(); }, []);
  const start = useCallback(() => { opener.current = document.activeElement; setState('on'); }, []);
  const view = state === 'on' ? <Guard instead={null}><Suspense fallback={null}><Tour onEnd={end} /></Suspense></Guard> : state === 'offer' && (
    <aside className="tour-offer" aria-label="Guided tour"><p><b>New here?</b> See how it all works in about a minute.</p>
      <div><Button small onClick={start}>Start the tour</Button><Button small variant="outline" onClick={end}>Not now</Button></div></aside>);
  return [view, start];
}
