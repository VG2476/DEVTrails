import { useCallback, useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { useSearchParams } from 'react-router-dom';
import { ScoreLine } from '../components/common/charts';
import { BoardList } from '../components/common/BoardList';
import { RiskLens } from '../components/common/RiskLens';
import { Badge, Card, Cell, Drawer, Facts, Loaded, PageTitle, Simulated, ViewSwitch } from '../components/common/ui';
import { useData } from '../hooks/useData';
import { useView } from '../hooks/useView';
import { at, CAUSES, number, severity } from '../utils/format';

const SIGNALS = { weather: 'Rain', aqi: 'Air quality', heat: 'Heat', social: 'Civil disruption', platform: 'Delivery platform' };

function ZoneMap({ zones, onPick }) {
  const [map, setMap] = useState(null);
  const [mode, setMode] = useView('heatmap', 'lens');
  const layer = useRef(null);
  const pick = useRef(onPick);
  useEffect(() => { pick.current = onPick; });
  const box = useCallback((el) => {
    const made = L.map(el, { scrollWheelZoom: false, zoomSnap: 0.2 }); made.setView([20.8, 78.5], 4.6);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap contributors', maxZoom: 18 }).addTo(made);
    layer.current = L.layerGroup().addTo(made);
    setMap(made);
    return () => made.remove();
  }, []);
  useEffect(() => {
    layer.current.clearLayers();
    zones.forEach((z) => {
      const [label, colour] = severity(z.score);
      L.circleMarker([z.lat, z.lng], { radius: 8 + Math.min(10, z.workers / 4), color: '#fff', weight: 2, fillColor: colour, fillOpacity: 0.85 })
        .bindTooltip(`${z.area}: ${z.score ?? 'no data'} (${label})`).on('click', () => pick.current(z.pincode)).addTo(layer.current);
    });
  }, [zones]);
  const cities = [...new Map(zones.map((z) => [z.city, z])).values()];
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3"><div className="flex flex-wrap gap-2">{[['All India', [20.8, 78.5], 4.6], ...cities.map((z) => [z.city, [z.lat, z.lng], 11])].map(([name, at_, zoom]) => <button key={name} type="button" className="filter-chip inactive !py-1" onClick={() => map.setView(at_, zoom)}>{name}</button>)}</div>
        <ViewSwitch label="Risk on the map" value={mode} onChange={setMode} options={[['lens', 'Lens'], ['all', 'Whole map'], ['off', 'Map only']]} /></div>
      <div className="relative"><div ref={box} className="h-[480px] rounded-xl z-0" aria-label="Map of covered areas" />{map && <RiskLens map={map} zones={zones} mode={mode} />}</div>
    </>
  );
}

function ZoneDetail({ pincode, onClose }) {
  const zone = useData(`/zones/${pincode}`, { on: ['dci'] });
  const settings = useData('/settings');
  return (
    <Drawer title={zone.data ? `${zone.data.area}, ${zone.data.city}` : 'Area'} onClose={onClose}><Loaded from={zone}>{(z) => (
      <div className="space-y-6">
        <div className="flex items-center gap-3"><span className="text-4xl font-bold">{z.score ?? '–'}</span><Badge kind={severity(z.score)[2]}>{severity(z.score)[0]}</Badge><Simulated when={z.simulated} /></div>
        <p className="text-sm">Checked {at(z.checked_at)} using {z.signals_used ?? 0} of 5 signals. {z.signals.platform == null && 'Delivery platforms share no public data, so that signal is used only in simulated runs.'}</p>
        <div className="space-y-2">{Object.entries(SIGNALS).map(([key, name]) => { const v = z.signals[key]; const old = z.detail[key]?.old; return (
          <div key={key} className="text-sm"><div className="flex justify-between"><span>{name}{old && ' (older reading)'}</span><span className="font-medium">{v == null ? 'No data' : v}</span></div><div className="severity-bar mt-1"><div className="severity-fill" style={{ width: `${v ?? 0}%`, background: severity(v)[1] }} /></div></div>); })}</div>
        <Facts rows={[z.detail.weather && ['Rain and temperature', `${z.detail.weather.rain} mm/h, ${z.detail.weather.temp}°C (${z.detail.weather.source})`], z.detail.weather?.rain_24h != null && ['Rain in the last 24 hours', `${z.detail.weather.rain_24h} mm`], z.detail.aqi && ['Air quality index', `${z.detail.aqi.aqi} (${z.detail.aqi.source})`], z.detail.official && ['Official alert', z.detail.official], ['Registered workers', number(z.workers)]]} />
        {z.detail.social?.headlines?.length > 0 && <div className="text-sm"><h3 className="text-sm mb-1">Headlines counted</h3><ul className="list-disc pl-5">{z.detail.social.headlines.map((h) => <li key={h}>{h}</li>)}</ul></div>}
        <div><h3 className="text-sm mb-2">Score, last 7 days</h3>{z.history.length ? <ScoreLine data={z.history} label={at} trigger={settings.data?.trigger_score ?? 65} /> : <p className="text-sm">No checks yet.</p>}</div>
        <div><h3 className="text-sm mb-2">Past disruptions</h3><Loaded from={{ data: z.events }} empty="None recorded">{(events) => <BoardList name="disruptions" label="Past disruptions" items={events} head={['Started', 'Cause', 'Peak', '']} card={(e) => ({ title: CAUSES[e.cause], sub: at(e.started_at), tags: e.excluded_reason ? <Badge>Not covered</Badge> : e.is_simulated ? <Simulated when /> : null, foot: 'Peak score', value: e.peak_score, tone: 'info' })} row={(e) => <tr key={e.id}><Cell>{at(e.started_at)}</Cell><Cell>{CAUSES[e.cause]}</Cell><Cell>{e.peak_score}</Cell><Cell>{e.excluded_reason ? <Badge>Not covered</Badge> : <Simulated when={e.is_simulated} />}</Cell></tr>} />}</Loaded></div>
      </div>)}</Loaded></Drawer>
  );
}

export default function Heatmap() {
  const zones = useData('/zones', { on: ['dci'] });
  const settings = useData('/settings');
  const top = zones.data?.filter((z) => z.score != null).sort((a, b) => b.score - a.score)[0];
  const [params, setParams] = useSearchParams();
  const pick = (pincode) => setParams({ area: pincode });
  return (
    <>
      <PageTitle title="Heatmap" text="Each area is scored from 0 to 100 every five minutes. Cover starts paying at the trigger score. Move the lens to see the risk under the map." figure={top && { shape: 'ring', value: top.score, fill: top.score, mark: settings.data?.trigger_score ?? 65, label: `Highest score now, ${top.area}` }} />
      <Loaded from={zones} empty="No areas set up">{(list) => (
        <>
          <Card><ZoneMap zones={list} onPick={pick} /><div className="flex flex-wrap gap-4 mt-3 text-xs">{[20, 50, 70, 90].map((s) => <span key={s} className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full" style={{ background: severity(s)[1] }} />{severity(s)[0]}</span>)}<span>A bigger circle means more workers.</span></div></Card>
          <Card title="All areas"><BoardList up name="areas" label="All areas" items={list} id={(z) => z.pincode} head={['Area', 'City', 'Score', 'Workers', 'Checked', '']}
            card={(z) => ({ title: z.area, sub: `${z.city}, ${z.pincode}`, tags: <><Badge kind={severity(z.score)[2]}>{severity(z.score)[0]}</Badge><Simulated when={z.simulated} /></>, foot: <>{number(z.workers)} workers<br />{at(z.checked_at)}</>, value: z.score ?? '–', tone: { success: 'good', warning: 'warn', danger: 'bad' }[severity(z.score)[2]], onOpen: () => pick(z.pincode) })} row={(z) => (
            <tr key={z.pincode}><Cell><button type="button" onClick={() => pick(z.pincode)} className="text-emerald-700 dark:text-emerald-400 hover:underline">{z.area}</button> <span className="text-xs text-gray-500 dark:text-gray-400">{z.pincode}</span></Cell><Cell>{z.city}</Cell><Cell><Badge kind={severity(z.score)[2]}>{z.score ?? '–'} {severity(z.score)[0]}</Badge></Cell><Cell>{z.workers}</Cell><Cell className="whitespace-nowrap">{at(z.checked_at)}</Cell><Cell><Simulated when={z.simulated} /></Cell></tr>)} /></Card>
        </>)}</Loaded>
      {params.get('area') && <ZoneDetail pincode={params.get('area')} onClose={() => setParams({})} />}
    </>
  );
}
