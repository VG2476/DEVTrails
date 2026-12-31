const CLOUD = 'M13 29a8 8 0 0 1 .8-16A11 11 0 0 1 35 15.500a7 7 0 0 1-.6 13.500Z';
const DRAW = {
  weather: <><path className="ci-body" d={CLOUD} /><path className="ci-drop" d="M16 34v5" /><path className="ci-drop" d="M24 34v5" /><path className="ci-drop" d="M32 34v5" /></>,
  heat: <><circle className="ci-body" cx="24" cy="24" r="8" /><g className="ci-turn">{Array.from({ length: 8 }, (_, i) => <path key={i} d="M24 11V6" transform={`rotate(${i * 45} 24 24)`} />)}</g></>,
  aqi: <><path className="ci-drift" d="M8 17h22a4 4 0 1 0-4-4" /><path className="ci-drift" d="M6 25h30a4 4 0 1 1-4 4" /><path className="ci-drift" d="M12 33h12" /></>,
  social: <><path className="ci-body" d="M9 20v8h6l12 7V13l-12 7Z" /><path className="ci-wave" d="M32 19a7 7 0 0 1 0 10" /><path className="ci-wave" d="M36 15a13 13 0 0 1 0 18" /></>,
  platform: <><rect className="ci-body" x="14" y="7" width="20" height="34" rx="4" /><path className="ci-blink" d="m20 20 8 8m0-8-8 8" /></>,
  data_outage: <><path className="ci-body" d={CLOUD} /><path className="ci-blink" d="m20 34 8 7m0-7-8 7" /></>,
};
/** What caused a disruption, as a small picture. It moves only while its cause is being looked at. */
export const CauseIcon = ({ cause, moving = false }) => <svg className="cause-icon" viewBox="0 0 48 48" data-moving={moving || undefined} aria-hidden="true">{DRAW[cause] || DRAW.data_outage}</svg>;
