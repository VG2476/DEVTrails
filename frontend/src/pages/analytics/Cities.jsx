import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Panel } from '../../components/common/Panel';
import { Empty } from '../../components/common/ui';
import { useData } from '../../hooks/useData';
import { number, rupees } from '../../utils/format';

const INDIA = [[8.5, 70], [31, 88]]; const BIG = 92;

function Glow({ cities, now, onPick }) {
  const map = useRef(null); const layer = useRef(null); const marks = useRef(new Map()); const pick = useRef(onPick);
  useEffect(() => { pick.current = onPick; });
  const box = useCallback((el) => {
    const made = L.map(el, { scrollWheelZoom: false, zoomSnap: 0.1, keyboard: false }); made.fitBounds(INDIA); map.current = made;
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap contributors', maxZoom: 12 }).addTo(made); layer.current = L.layerGroup().addTo(made);
    const watch = new ResizeObserver(() => { made.invalidateSize({ animate: false }); made.fitBounds(INDIA, { animate: false }); }); watch.observe(el);
    return () => { watch.disconnect(); made.remove(); };
  }, []);
  useEffect(() => {
    const top = Math.max(...cities.map((c) => c.paid)); layer.current.clearLayers(); marks.current.clear();
    cities.filter((c) => c.paid > 0).forEach((c) => {
      const size = Math.max(12, BIG * Math.sqrt(c.paid / top)); const el = document.createElement('span'); el.className = 'city-glow'; el.style.setProperty('--size', `${size}px`); // the circle's surface follows the amount
      const label = document.createElement('b'); label.textContent = c.city; el.append(document.createElement('i'), label); marks.current.set(c.city, el);
      L.marker([c.lat, c.lng], { icon: L.divIcon({ html: el, className: '', iconSize: [size, size] }), keyboard: false }).on('mouseover', () => pick.current(c.city)).on('click', () => pick.current(c.city)).addTo(layer.current);
    });
  }, [cities]);
  useEffect(() => { marks.current.forEach((el, city) => { el.toggleAttribute('data-now', city === now); }); }, [now, cities]);
  return <div ref={box} className="glow-map" aria-hidden="true" />;
}

export function Cities({ cities }) {
  const zones = useData('/zones', { every: 1e8 }); const [chosen, setChosen] = useState(null); const now = cities.find((c) => c.city === chosen)?.city ?? cities[0]?.city;
  // A city stands in the middle of its covered areas. The API has no amounts below city level.
  const placed = useMemo(() => cities.flatMap((c) => { const mine = zones.data?.filter((z) => z.city === c.city) || []; const mean = (key) => mine.reduce((n, z) => n + z[key], 0) / mine.length; return mine.length ? [{ ...c, lat: mean('lat'), lng: mean('lng') }] : []; }), [cities, zones.data]);
  return (
    <Panel title="Paid by city" note="A bigger light means more paid out." className="span-7" table={cities.length > 0 && { head: ['City', 'Paid', 'Claims'], rows: cities.map((c) => [c.city, rupees(c.paid), number(c.claims)]) }}>
      {cities.length ? <div className="cities">
        {placed.length > 0 && <Glow cities={placed} now={now} onPick={setChosen} />}
        <ul className="rows">{cities.map((c) => <li key={c.city}><button type="button" aria-pressed={c.city === now} onClick={() => setChosen(c.city)} onFocus={() => setChosen(c.city)} onPointerEnter={() => setChosen(c.city)}><span><b>{c.city}</b><small>{number(c.claims)} {c.claims === 1 ? 'claim' : 'claims'}</small></span><strong>{rupees(c.paid)}</strong></button></li>)}</ul>
      </div> : <Empty>No claims in this period</Empty>}
    </Panel>
  );
}
