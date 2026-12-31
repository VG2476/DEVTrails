import { trace } from '../../story/scene';

/** A speech bubble around the number. */
const bubble = (x, { left, top, width: w, height: h }) => { x.lineWidth = 7; x.lineJoin = 'round'; x.beginPath(); x.roundRect(left + 6, top + 6, w - 12, h - 40, 26); x.stroke(); x.beginPath(); x.moveTo(left + 44, top + h - 34); x.lineTo(left + 44, top + h - 4); x.lineTo(left + 86, top + h - 34); x.stroke(); };

const DRAW = {
  /** Lands exactly on the real text underneath, which is there for screen readers and for browsers without WebGL. */
  text(x, box, { value, size }) { x.font = `800 ${size}px "Anek Latin"`; const m = x.measureText(value); x.fillText(value, box.left, box.top + box.height / 2 + (m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2); },
  ring(x, box, { fill, mark }) {
    const r = box.width / 2 - 16; const cx = box.left + box.width / 2; const cy = box.top + box.height / 2; const at = (v) => Math.PI * (0.75 + 1.5 * (v / 100));
    x.lineCap = 'round'; x.lineWidth = 1.6; x.beginPath(); x.arc(cx, cy, r + 13, at(0), at(100)); x.stroke();
    x.lineWidth = 13; x.beginPath(); x.arc(cx, cy, r, at(0), at(Math.max(1, fill))); x.stroke();
    if (mark) { x.lineWidth = 4; x.beginPath(); x.moveTo(cx + Math.cos(at(mark)) * (r + 6), cy + Math.sin(at(mark)) * (r + 6)); x.lineTo(cx + Math.cos(at(mark)) * (r + 24), cy + Math.sin(at(mark)) * (r + 24)); x.stroke(); }
  },
  line(x, box, { data }) {
    const top = Math.max(1, ...data); const px = (i) => box.left + 8 + ((box.width - 16) * i) / Math.max(1, data.length - 1); const py = (v) => box.top + box.height - 10 - (box.height - 24) * (v / top);
    x.lineJoin = 'round'; x.lineWidth = 7; x.beginPath(); data.forEach((v, i) => x.lineTo(px(i), py(v))); x.stroke();
    data.forEach((v, i) => { x.beginPath(); x.arc(px(i), py(v), 8, 0, 7); x.fill(); });
  },
  bubble,
  /** The GigKavach symbol, from the same outline as Mark.jsx. */
  mark(x, box) { const k = box.height / 54; x.save(); x.translate(box.left + (box.width - 48 * k) / 2, box.top); x.scale(k, k); x.lineCap = 'round'; x.lineJoin = 'round'; x.lineWidth = 7; x.stroke(new Path2D('M42 11.5Q33 10.7 24 5 15 10.7 6 11.5 4.8 37 24 49 41 38 42.3 27H29')); x.fillRect(18.5, 21, 12, 12); x.restore(); },
};

/** Turns a page's figure into spots for the drops. In a storm, a third of them keep falling as rain. */
export function paint(spec, canvas, storm) {
  let box = null; let size = 0;
  return (n, w, h) => {
    if (spec.el?.isConnected) { const r = spec.el.getBoundingClientRect(); const c = canvas.getBoundingClientRect(); box = { left: r.left - c.left, top: r.top - c.top, width: r.width, height: r.height }; size = parseFloat(getComputedStyle(spec.el).fontSize); }
    const spots = trace(n, w, h, (x) => { if (box) DRAW[spec.shape](x, box, { ...spec, size }); });
    if (storm) for (let i = 0; i < n * 0.3; i += 1) spots[i * 4 + 2] = 1;
    return spots;
  };
}
