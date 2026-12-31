/**
 * One WebGL canvas behind the whole story. The same few thousand drops are rain, then words, then a
 * score ring, a timeline, a rupee sign and a shield, while the city behind goes from storm to morning.
 * Plain WebGL 2, no library.
 */
const BACK = `#version 300 es
precision highp float;
uniform vec2 uRes, uPtr, uLook; uniform float uTime, uRain, uAlert, uDay, uSplit, uTouch;
out vec4 color;
float hash(float n) { return fract(sin(n * 91.3458) * 47453.5453); }
vec2 hash2(vec2 p) { return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453); }

float block(float x, float k, float low, float high, float seed) { float id = floor(x * k); return low + (high - low) * hash(id + seed); }

vec3 city(vec2 uv) {
  float wide = uRes.x / uRes.y;
  vec3 night = mix(mix(vec3(.20, .30, .42), vec3(.52, .24, .16), uAlert), vec3(.030, .085, .165), smoothstep(.12, .85, uv.y));
  vec3 morning = mix(vec3(.99, .93, .84), vec3(.80, .90, .95), smoothstep(.15, .8, uv.y));
  vec3 c = mix(night, morning, uDay);
  for (int i = 0; i < 2; i++) {
    float f = float(i), k = 5. + f * 4., x = uv.x * wide + f * .37 + uLook.x * (.012 + f * .03);
    float top = block(x, k, .24 - f * .06, .56 - f * .2, 7. + f * 13.);
    float in_ = smoothstep(.004, -.004, uv.y + uLook.y * (.006 + f * .014) - top);
    vec3 wall = mix(mix(vec3(.075, .14, .235), vec3(.04, .085, .155), f), mix(vec3(.70, .81, .86), vec3(.58, .72, .79), f), uDay);
    vec2 cell = vec2(fract(x * k) * 6., uv.y * 46.), id = floor(cell) + floor(x * k) * 31. + f * 77.;
    vec2 r = hash2(id); vec2 q = fract(cell);
    float win = step(.25, q.x) * step(q.x, .75) * step(.3, q.y) * step(q.y, .7) * step(.62, r.x) * step(.6, cell.x) * step(cell.x, 5.4);
    wall += win * mix(vec3(.85, .55, .25) * (.35 + .5 * r.y), vec3(.10, .09, .06), uDay) * (1. - .25 * f);
    c = mix(c, wall, in_);
    // Mist lies between the rows of buildings, thicker in the rain.
    float mist = .5 + .5 * sin(uv.x * wide * 2.3 + uTime * .05 + f * 2.) * sin(uv.x * wide * 5.1 - uTime * .03);
    c = mix(c, night * 1.25, (1. - uDay) * (1. - f) * smoothstep(.34, .06, uv.y) * mist * (.28 + .3 * uRain));
  }
  // Street lights and traffic, out of focus.
  for (int i = 0; i < 9; i++) {
    float f = float(i); vec2 p = vec2(fract(hash(f) + uTime * .006 * (hash(f + 3.) - .5)) * wide, .05 + .16 * hash(f + 9.));
    float d = length(vec2(uv.x * wide, uv.y) - p), r = .025 + .035 * hash(f + 5.);
    vec3 lamp = mix(vec3(1., .62, .26), hash(f + 2.) > .55 ? vec3(1., .30, .22) : vec3(.35, .85, .70), step(.45, hash(f + 1.)));
    c += lamp * smoothstep(r, r * .55, d) * .34 * (1. - uDay);
  }
  return c;
}

// Drops on the window. Each bends the light behind it like a small lens.
vec2 drops(vec2 uv, float scale, float speed) {
  vec2 g = uv * scale * vec2(1.7, 1.); float column = floor(g.x); g.y += uTime * speed * (.4 + hash(column + scale)) + hash(column) * 9.;
  vec2 id = floor(g), f = fract(g) - .5, h = hash2(id + scale);
  vec2 q = (f - (h - .5) * .55) * vec2(1., .72); float r = .05 + .15 * h.x * h.x * h.x, d = length(q);
  return q * smoothstep(r, r * .6, d) * step(.35, h.y) * (.6 + .4 * sin(uTime * .7 + h.y * 6.28));
}

void main() {
  vec2 uv = gl_FragCoord.xy / uRes; float wide = uRes.x / uRes.y; vec2 p = vec2(uv.x * wide, uv.y);
  vec2 bend = (drops(p, 7., .16) * 1.6 + drops(p + 3.7, 15., .05) * .8) * uRain;
  bend += vec2(sin(uv.y * 11. + uTime * .9), cos(uv.x * 9. - uTime * .7)) * .0035 * (uRain + uAlert);
  vec2 away = p - vec2(uPtr.x * wide, uPtr.y); float l = length(away) + 1e-4;
  bend += away / l * sin(l * 34. - uTime * 7.) * exp(-l * 6.) * uTouch * .035;
  vec2 split = (uv - .5) * uSplit + bend * uSplit * 2.;
  color = vec4(city(uv - bend + split).r, city(uv - bend).g, city(uv - bend - split).b, 1.);
  color.rgb += max(0., dot(bend, vec2(-.25, .9))) * 2.2 * (1. - uDay);
}`;

const DROP_V = `#version 300 es
in vec4 aFrom, aTo, aSeed;
uniform vec2 uRes, uPtr; uniform float uTime, uMix, uTouch, uDpr, uDot;
out float vLong, vTone, vSeen;
vec2 place(vec4 s) {
  if (s.z > 1.5) return vec2(aSeed.x * uRes.x + sin(uTime * .3 + aSeed.y * 40.) * 30., aSeed.y * uRes.y + cos(uTime * .24 + aSeed.x * 40.) * 26.);
  if (s.z > .5) { float y = mod(aSeed.y * uRes.y * 1.3 + uTime * (480. + 560. * aSeed.z), uRes.y * 1.3) - uRes.y * .15; return vec2(aSeed.x * uRes.x * 1.1 - y * .07, y); }
  return s.xy + vec2(sin(uTime * 1.3 + aSeed.x * 60.), cos(uTime * 1.1 + aSeed.y * 60.)) * .7;
}
void main() {
  float m = smoothstep(aSeed.w * .42, .58 + aSeed.w * .42, uMix);
  vec2 p = mix(place(aFrom), place(aTo), m);
  p += vec2(sin(aSeed.x * 37.), cos(aSeed.z * 29.)) * sin(m * 3.1416) * 90. * aSeed.y;
  vec2 d = p - uPtr; float l = length(d) + .01;
  p += d / l * exp(-l * l / 9000.) * 46. * uTouch;
  vLong = mix(step(.5, aFrom.z) * step(aFrom.z, 1.5), step(.5, aTo.z) * step(aTo.z, 1.5), m);
  vTone = aSeed.z; vSeen = mix(aFrom.w, aTo.w, m);
  gl_Position = vec4(p / uRes * vec2(2., -2.) + vec2(-1., 1.), 0., 1.);
  gl_PointSize = uDpr * mix(uDot * (.85 + aSeed.y * .4), 15. + aSeed.z * 12., vLong);
}`;

const DROP_F = `#version 300 es
precision highp float;
in float vLong, vTone, vSeen; uniform vec3 uLight, uAccent; uniform float uWarm; out vec4 color;
void main() {
  vec2 q = gl_PointCoord - .5; q.x += q.y * .07 * vLong;
  float round_ = smoothstep(.5, .28, length(q)), streak = smoothstep(.055, .0, abs(q.x)) * smoothstep(.5, .1, abs(q.y)) * .42;
  vec3 c = mix(uLight, uAccent, step(1. - uWarm, vTone));
  color = vec4(c, mix(round_, streak, vLong) * vSeen);
}`;

const rand = (seed) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

/** Picks n spots inside whatever paint() draws, in page pixels. */
export function trace(n, w, h, paint) {
  const c = document.createElement('canvas'); const k = Math.min(1, 1400 / w);
  c.width = Math.round(w * k); c.height = Math.round(h * k);
  const x = c.getContext('2d', { willReadFrequently: true }); x.scale(k, k); x.fillStyle = '#fff'; x.strokeStyle = '#fff'; paint(x);
  const { data } = x.getImageData(0, 0, c.width, c.height); const spots = [];
  for (let i = 3; i < data.length; i += 4) if (data[i] > 128) spots.push((i - 3) / 4);
  const next = rand(7); const out = new Float32Array(n * 4);
  // Evenly through the ink, so letters look solid; 7919 is prime, which scatters neighbours in the order they move.
  for (let i = 0; i < n; i += 1) { const s = spots.length ? spots[Math.floor((((i * 7919) % n) + next()) / n * spots.length) % spots.length] : 0; out.set([((s % c.width) + next()) / k, (Math.floor(s / c.width) + next()) / k, 0, 1], i * 4); }
  return out;
}

function words(n, w, h, lines) {
  return trace(n, w, h, (x) => {
    const edge = w < 700 ? 24 : Math.max(48, (w - 1280) / 2); let size = Math.min(h * 0.27, 230);
    const font = (s) => `800 ${s}px "Anek Latin"`;
    x.font = font(size); const widest = Math.max(...lines.map((l) => x.measureText(l).width));
    size *= Math.min(1, (w - edge * 2) / widest); x.font = font(size); x.textBaseline = 'alphabetic';
    lines.forEach((l, i) => x.fillText(l, edge, h * (w < 700 ? 0.3 : 0.36) + i * size * 0.92));
  });
}

export const shieldPath = (x, cx, top, h) => {
  const w = h * 0.42; x.beginPath(); x.moveTo(cx, top);
  x.quadraticCurveTo(cx + w * 0.5, top + h * 0.13, cx + w, top + h * 0.14); x.quadraticCurveTo(cx + w * 1.08, top + h * 0.72, cx, top + h);
  x.quadraticCurveTo(cx - w * 1.08, top + h * 0.72, cx - w, top + h * 0.14); x.quadraticCurveTo(cx - w * 0.5, top + h * 0.13, cx, top); x.closePath();
};

const ring = (n, w, h, full) => trace(n, w, h, (x) => {
  const narrow = w < 900; const r = Math.min(h * (narrow ? 0.145 : 0.31), w * 0.36); const cx = narrow ? w / 2 : w * 0.7; const cy = h * (narrow ? 0.27 : 0.5);
  x.lineCap = 'round'; x.lineWidth = r * 0.13; x.beginPath(); x.arc(cx, cy, r, Math.PI * 0.75, Math.PI * (0.75 + 1.5 * full)); x.stroke();
  x.lineWidth = 2; x.beginPath(); x.arc(cx, cy, r * 1.16, Math.PI * 0.75, Math.PI * 2.25); x.stroke();
  // The notch at 65.
  const a = Math.PI * (0.75 + 1.5 * 0.65); x.lineWidth = 5; x.beginPath(); x.moveTo(cx + Math.cos(a) * r * 1.09, cy + Math.sin(a) * r * 1.09); x.lineTo(cx + Math.cos(a) * r * 1.27, cy + Math.sin(a) * r * 1.27); x.stroke();
});

const SHAPES = {
  rain: (n) => new Float32Array(n * 4).map((_, i) => [0, 0, 1, i / 4 < n * 0.22 ? 1 : 0][i % 4]),
  drift: (n) => new Float32Array(n * 4).map((_, i) => [0, 0, 2, i / 4 < n * 0.07 ? 0.5 : 0][i % 4]),
  first: (n, w, h) => words(n, w, h, w < 700 ? ['Rain', 'stops', 'work.'] : ['Rain stops', 'work.']),
  second: (n, w, h) => words(n, w, h, w < 700 ? ["It shouldn't", 'stop pay.'] : ["It shouldn't", 'stop pay.']),
  low: (n, w, h) => ring(n, w, h, 0.4),
  ring: (n, w, h) => ring(n, w, h, 0.95),
  line: (n, w, h) => trace(n, w, h, (x) => { x.lineWidth = 5; x.beginPath(); for (let i = 0; i <= 80; i += 1) x.lineTo((w * i) / 80, h * 0.86 + Math.sin(i * 0.22) * 9); x.stroke(); }),
  rupee: (n, w, h) => trace(n, w, h, (x) => { const s = Math.min(h * 0.86, w * 0.9); x.font = `800 ${s}px "Anek Latin"`; x.textAlign = 'center'; x.fillText('₹', w / 2, h * 0.5 + s * 0.3); }),
  shield: (n, w, h) => trace(n, w, h, (x) => { const narrow = w < 900; const s = h * (narrow ? 0.44 : 0.92); const cy = h * (narrow ? 0.27 : 0.5); x.lineWidth = narrow ? 3 : 6; const cx = narrow ? w / 2 : w * 0.3; for (const k of [1, 0.88, 0.76]) { shieldPath(x, cx, cy - s * k * 0.49, s * k); x.stroke(); } }),
  dots: (n, w, h) => { const out = new Float32Array(n * 4); const gap = 44; const across = Math.ceil(w / gap); for (let i = 0; i < n; i += 1) { const row = Math.floor(i / across); out.set([(i % across) * gap + 12, row * gap + 12, 0, row * gap < h ? 0.45 : 0], i * 4); } return out; },
};

function program(gl, vertex, fragment) {
  const p = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const s = gl.createShader(type); gl.shaderSource(s, source); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  return [p, new Proxy({}, { get: (cache, name) => (cache[name] ??= gl.getUniformLocation(p, name)) })];
}

const FULL = `#version 300 es
in vec2 aAt; void main() { gl_Position = vec4(aAt, 0., 1.); }`;

/** Returns null where WebGL 2 is missing; the page then shows its plain version. */
export function createScene(canvas, { still = false, drops, dot } = {}) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false });
  if (!gl) return null;
  const [back, b] = program(gl, FULL, BACK);
  const [drop, d] = program(gl, DROP_V, DROP_F);
  let count = Math.min(window.innerWidth, window.innerHeight) < 700 ? 7000 : drops ?? 16000;
  let quality = 0.6; let w = 1; let h = 1; let dpr = 1; let raf = 0; let shown = ''; let cache = {}; let last = 0; let slow = 0; let frames = 0; let awake = true; const custom = {};
  const state = { from: 'rain', to: 'rain', mix: 0, rain: 1, alert: 0, day: 0, split: 0, warm: 0 };
  const pointer = { x: -999, y: -999, touch: 0 }; const look = { x: 0, y: 0, toX: 0, toY: 0 };

  const buffer = (data) => { const it = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, it); if (data) gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return it; };
  const next = rand(11); const seeds = buffer(new Float32Array(count * 4).map(() => next())); const from = buffer(); const to = buffer();
  const corners = buffer(new Float32Array([-1, -1, 3, -1, -1, 3]));
  const attribute = (p, name, buf, size) => { const at = gl.getAttribLocation(p, name); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0); };
  const backArray = gl.createVertexArray(); gl.bindVertexArray(backArray); attribute(back, 'aAt', corners, 2);
  const dropArray = gl.createVertexArray(); gl.bindVertexArray(dropArray); attribute(drop, 'aFrom', from, 4); attribute(drop, 'aTo', to, 4); attribute(drop, 'aSeed', seeds, 4);
  // The city is drawn smaller and stretched: it is out of focus anyway, and this keeps weak phones smooth.
  const small = gl.createFramebuffer(); const texture = gl.createTexture(); let sw = 1; let sh = 1;

  function size() {
    dpr = Math.min(window.devicePixelRatio || 1, 2); w = canvas.clientWidth || window.innerWidth; h = canvas.clientHeight || window.innerHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); sw = Math.max(2, Math.round(w * quality)); sh = Math.max(2, Math.round(h * quality));
    gl.bindTexture(gl.TEXTURE_2D, texture); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, sw, sh, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, small); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    cache = {}; shown = '';
  }
  const shape = (name) => (cache[name] ??= (custom[name] || SHAPES[name])(count, w, h));

  function draw(now) {
    const t = still ? 12 : (now / 1000) % 3600;
    if (shown !== `${state.from}>${state.to}`) {
      gl.bindBuffer(gl.ARRAY_BUFFER, from); gl.bufferData(gl.ARRAY_BUFFER, shape(state.from), gl.DYNAMIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, to); gl.bufferData(gl.ARRAY_BUFFER, shape(state.to), gl.DYNAMIC_DRAW); shown = `${state.from}>${state.to}`;
    }
    pointer.touch *= 0.965; look.x += (look.toX - look.x) * 0.06; look.y += (look.toY - look.y) * 0.06;
    gl.bindFramebuffer(gl.FRAMEBUFFER, small); gl.viewport(0, 0, sw, sh); gl.disable(gl.BLEND); gl.useProgram(back); gl.bindVertexArray(backArray);
    gl.uniform2f(b.uRes, sw, sh); gl.uniform2f(b.uPtr, pointer.x / w, 1 - pointer.y / h); gl.uniform1f(b.uTime, t); gl.uniform2f(b.uLook, look.x, look.y); gl.uniform1f(b.uTouch, pointer.touch);
    gl.uniform1f(b.uRain, state.rain); gl.uniform1f(b.uAlert, state.alert); gl.uniform1f(b.uDay, state.day); gl.uniform1f(b.uSplit, state.split);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, small); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null);
    gl.blitFramebuffer(0, 0, sw, sh, 0, 0, canvas.width, canvas.height, gl.COLOR_BUFFER_BIT, gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(drop); gl.bindVertexArray(dropArray); const k = state.day; const lerp = (x, y) => x + (y - x) * k;
    gl.uniform2f(d.uRes, w, h); gl.uniform2f(d.uPtr, pointer.x, pointer.y); gl.uniform1f(d.uTime, t); gl.uniform1f(d.uMix, state.mix); gl.uniform1f(d.uTouch, pointer.touch); gl.uniform1f(d.uDpr, dpr); gl.uniform1f(d.uDot, dot ?? (w < 700 ? 2.6 : 3.7));
    gl.uniform3f(d.uLight, lerp(0.86, 0.06), lerp(0.93, 0.55), lerp(0.97, 0.4)); gl.uniform3f(d.uAccent, lerp(1, 0.1), lerp(0.55, 0.66), lerp(0.28, 0.46)); gl.uniform1f(d.uWarm, state.warm);
    gl.drawArrays(gl.POINTS, 0, count);
  }

  function frame(now) {
    raf = 0;
    if (gl.isContextLost() || document.hidden || !awake) return;
    // A slow device gets a simpler picture instead of a jerky one.
    if (last && now - last < 200) { frames += 1; slow += now - last; }
    if (frames === 45) { if (slow / frames > 26 && quality > 0.25) { quality -= 0.2; count = Math.round(count * 0.75); size(); } frames = 0; slow = 0; }
    last = now; draw(now);
    if (!still) raf = requestAnimationFrame(frame);
  }
  const wake = () => { if (!raf) { last = 0; raf = requestAnimationFrame(frame); } };
  const resize = () => { size(); wake(); };
  const restore = () => window.location.reload();
  const lost = (e) => e.preventDefault();
  size(); wake();
  window.addEventListener('resize', resize); document.addEventListener('visibilitychange', wake);
  canvas.addEventListener('webglcontextlost', lost); canvas.addEventListener('webglcontextrestored', restore);
  return {
    set(changes) { Object.assign(state, changes); if (still) wake(); },
    point(x, y) { if (!still) { pointer.touch = Math.min(1, pointer.touch + Math.hypot(x - pointer.x, y - pointer.y) / 260); } pointer.x = x; pointer.y = y; if (!still) { look.toX = (x / w) * 2 - 1; look.toY = (y / h) * 2 - 1; } },
    /** Adds a shape of the page's own. Only the last few are kept, since numbers change all day. */
    define(name, draw) { custom[name] = draw; delete cache[name]; const names = Object.keys(custom); for (const old of names.slice(0, -6)) if (old !== state.from && old !== state.to) { delete custom[old]; delete cache[old]; } },
    resize() { if (canvas.clientWidth !== w || canvas.clientHeight !== h) resize(); },
    run(on) { awake = on; if (on) wake(); },
    stats: () => ({ quality, count }),
    destroy() {
      cancelAnimationFrame(raf); raf = 1; window.removeEventListener('resize', resize); document.removeEventListener('visibilitychange', wake);
      canvas.removeEventListener('webglcontextrestored', restore); gl.getExtension('WEBGL_lose_context')?.loseContext();
    },
  };
}
