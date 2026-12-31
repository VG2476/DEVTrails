const DAY = 864e5;
export const place = (row, step) => Date.parse(row.at) / DAY / step; // where a row stands on the time line, counted in steps

/** The API leaves out days and weeks without any money, so they are put back as zero. step is in days. */
export function everyStep(rows, step) {
  if (!rows.length) return []; const by = new Map(rows.map((r) => [r.at, r])); const out = []; const counted = rows.some((r) => r.count != null); // a count is never made up
  for (let t = Date.parse(rows[0].at); t <= Date.parse(rows.at(-1).at); t += step * DAY) { const at = new Date(t).toISOString().slice(0, 10); out.push(by.get(at) || { at, premiums: 0, payouts: 0, ...(counted && { count: 0 }) }); }
  return out;
}

/** The smooth curve through the points, as a number: it meets every point and never swings past its neighbours. */
export function heightAt(points, x) {
  if (x <= points[0][0]) return points[0][1]; if (x >= points.at(-1)[0]) return points.at(-1)[1];
  const slope = (i) => (points[i + 1][1] - points[i][1]) / (points[i + 1][0] - points[i][0]);
  const lean = (i) => { if (i === 0) return slope(0); if (i === points.length - 1) return slope(i - 1); const [a, b] = [slope(i - 1), slope(i)]; return a * b <= 0 ? 0 : (2 * a * b) / (a + b); };
  const i = points.findIndex((p) => p[0] > x) - 1; const [x0, y0] = points[i]; const [x1, y1] = points[i + 1]; const w = x1 - x0; const t = (x - x0) / w;
  return y0 * (1 + 2 * t) * (1 - t) ** 2 + lean(i) * w * t * (1 - t) ** 2 + y1 * t * t * (3 - 2 * t) - lean(i + 1) * w * t * t * (1 - t);
}

export const barWidth = (view, width) => Math.min(0.3, (30 * (view.b - view.a)) / width);
/**
 * The top edge of one series in pixels. view.bars runs from 0 (a curve) to 1 (bars), so one shape can flow into the other.
 * side is -1 or 1 for the bar's place in its pair, and 0 for the middle.
 */
export function outline(points, view, width, height, side) {
  const { a, b, top, bars } = view; const px = (x) => ((x - a) / (b - a)) * width; const wide = barWidth(view, width); const round = (4 * (b - a)) / width;
  const box = points.map(([x, y]) => { const middle = x + side * (wide / 2 + round / 4); return [middle - wide / 2, middle + wide / 2, y]; });
  const xs = Array.from({ length: 121 }, (_, i) => a + ((b - a) * i) / 120);
  if (bars > 0) box.forEach(([l, r]) => [0, 0.15, 0.4, 1].forEach((k) => xs.push(l - 1e-6, l + round * k, r - round * k, r + 1e-6)));
  points.forEach(([x]) => xs.push(x));
  const bar = (x) => { const hit = box.find(([l, r]) => x >= l && x <= r); if (!hit) return 0; const d = Math.min(1, Math.min(x - hit[0], hit[1] - x) / round); return Math.max(0, hit[2] - ((1 - Math.sqrt(1 - (1 - d) ** 2)) * 4 * top) / height); };
  return xs.filter((x) => x >= Math.min(a, points[0][0]) && x <= b).sort((m, n) => m - n).map((x) => { const inside = x >= points[0][0] && x <= points.at(-1)[0]; const y = (inside ? heightAt(points, x) : 0) * (1 - bars) + (bars > 0 ? bar(x) * bars : 0); return [px(x), height - (y / top) * height, inside]; }).filter((p) => bars > 0 || p[2]);
}
export const drawn = (line) => line.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');
