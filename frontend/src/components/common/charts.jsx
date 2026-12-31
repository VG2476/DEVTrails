import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useDark } from '../../hooks/useDark';
import { Button } from './ui';

// Checked for colour-blind separation and contrast on both backgrounds.
const inks = (dark) => (dark ? { blue: '#3987e5', text: '#cbd5e1', grid: '#213650', surface: '#0c1c31' } : { blue: '#2a78d6', text: '#4b5563', grid: '#e5e7eb', surface: '#ffffff' });

/** A chart that can also be read as a table. */
function Frame({ height, head, rows, children }) {
  const [table, setTable] = useState(false);
  return (
    <div>
      {table ? (
        <div className="overflow-auto" style={{ maxHeight: height }}><table className="w-full text-sm"><thead><tr>{head.map((h) => <th key={h} className="text-left py-1 pr-3 text-xs text-gray-500 dark:text-gray-400">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="py-1 pr-3">{c}</td>)}</tr>)}</tbody></table></div>
      ) : <div style={{ height }}><ResponsiveContainer width="100%" height="100%" debounce={80}>{children}</ResponsiveContainer></div>}
      <div className="text-right mt-1"><Button variant="outline" small className="!px-2 !py-0.5 !text-xs" onClick={() => setTable(!table)}>{table ? 'Show chart' : 'Show table'}</Button></div>
    </div>
  );
}
const tip = (c) => ({ contentStyle: { background: c.surface, border: `1px solid ${c.grid}`, borderRadius: 8, fontSize: 12 }, labelStyle: { color: c.text }, itemStyle: { color: c.text } });
const axis = (c) => ({ tick: { fill: c.text, fontSize: 11 }, tickLine: false, axisLine: false });

export function ScoreLine({ data, label, trigger }) {
  const c = inks(useDark());
  return (
    <Frame height={200} head={['Time', 'Score']} rows={data.map((d) => [label(d.at), d.score])}>
      <LineChart data={data} margin={{ top: 12, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke={c.grid} />
        <XAxis dataKey="at" tickFormatter={label} minTickGap={40} {...axis(c)} />
        <YAxis domain={[0, 100]} width={30} {...axis(c)} />
        <Tooltip labelFormatter={label} {...tip(c)} />
        <ReferenceLine y={trigger} stroke={c.text} strokeDasharray="4 4" label={{ value: `Pays from ${trigger}`, position: 'insideTopLeft', fill: c.text, fontSize: 11 }} />
        <Line name="Score" dataKey="score" stroke={c.blue} strokeWidth={2} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
      </LineChart>
    </Frame>
  );
}

export function HourBars({ data, label, name }) {
  const c = inks(useDark());
  return (
    <Frame height={220} head={['Hour from', name]} rows={data.map((d) => [label(d.at), d.count])}>
      <BarChart data={data} margin={{ top: 12, right: 8, left: 0, bottom: 0 }} barCategoryGap={2}>
        <CartesianGrid vertical={false} stroke={c.grid} />
        <XAxis dataKey="at" tickFormatter={label} minTickGap={40} {...axis(c)} />
        <YAxis allowDecimals={false} width={34} {...axis(c)} />
        <Tooltip labelFormatter={(at) => `Hour from ${label(at)}`} cursor={{ fill: c.grid, opacity: 0.5 }} {...tip(c)} />
        <Bar name={name} dataKey="count" fill={c.blue} radius={[4, 4, 0, 0]} maxBarSize={24} isAnimationActive={false} />
      </BarChart>
    </Frame>
  );
}
