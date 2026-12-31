import { useState } from 'react';
import { MoneyPanel } from '../components/common/MoneyPanel';
import { Loaded, PageTitle, Tabs } from '../components/common/ui';
import { useData } from '../hooks/useData';
import { rupees } from '../utils/format';
import { Causes } from './analytics/Causes';
import { Cities } from './analytics/Cities';
import { Plans } from './analytics/Plans';

export default function Analytics() {
  const [weeks, setWeeks] = useState('8'); const [kept, setKept] = useState(null);
  const data = useData(`/analytics?weeks=${weeks}`, { on: ['payouts'] });
  if (data.data && kept?.data !== data.data) setKept({ data: data.data, weeks });
  const waiting = data.loading && kept; const from = waiting ? { ...data, loading: false, data: kept.data } : data; // the old period stays, dimmed, until the new one can take its place
  return (
    <>
      <PageTitle title="Analytics" text="Where the money goes, by week, cause and city." figure={data.data && { shape: 'line', data: data.data.weeks.map((w) => w.payouts), value: '', label: `Payouts, week by week: ${rupees(data.data.weeks.reduce((sum, w) => sum + w.payouts, 0))}` }}><Tabs value={weeks} onChange={setWeeks} options={[['4', '4 weeks'], ['8', '8 weeks']]} /></PageTitle>
      <Loaded from={from}>{(d) => <div className="panels" aria-busy={Boolean(waiting)}><MoneyPanel title="Premiums and payouts by week" name="analytics" by="week" className="span-all" period={waiting ? kept.weeks : weeks} rows={d.weeks.map((w) => ({ at: w.week, premiums: w.premiums, payouts: w.payouts, count: w.payout_count }))} /><Causes causes={d.causes} /><Cities cities={d.cities} /><Plans plans={d.plans} /></div>}</Loaded>
    </>
  );
}
