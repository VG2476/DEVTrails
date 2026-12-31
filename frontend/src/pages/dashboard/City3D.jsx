import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';

const MAX = 32; // areas the ground shader can light
const PING = 2.6; // seconds one radar ring takes to spread
const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const TOWER_V = `
attribute vec3 aTint, aSize; attribute vec3 aInfo; // area, seed, disrupted
varying vec3 vN, vAt, vSize, vTint, vInfo; varying float vFar;
void main() {
  vN = normal; vSize = aSize; vTint = aTint; vInfo = aInfo; vAt = (position + .5) * aSize;
  vec4 eye = modelViewMatrix * instanceMatrix * vec4(position, 1.); vFar = -eye.z; gl_Position = projectionMatrix * eye;
}`;
const TOWER_F = `
precision highp float;
varying vec3 vN, vAt, vSize, vTint, vInfo; varying float vFar; uniform float uHover, uTime, uFog; uniform vec3 uAir;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void main() {
  bool top = vN.y > .5; float side = abs(vN.x) > .5 ? .62 : 1.; float on = step(abs(uHover - vInfo.x), .5);
  vec3 c = mix(vec3(.030, .075, .135), vec3(.09, .18, .285), vAt.y / 2.6) * side;
  if (top) c = mix(vec3(.085, .165, .25), vTint, .16 + .4 * on + .45 * vInfo.z);
  else {
    vec2 q = vec2(abs(vN.x) > .5 ? vAt.z : vAt.x, vAt.y) * vec2(9., 7.); vec2 cell = floor(q), f = fract(q); float r = hash(cell + vInfo.y * 91. + vN.xz * 7.);
    float pane = step(.22, f.x) * step(f.x, .78) * step(.25, f.y) * step(f.y, .75) * step(.58, r);
    c += pane * mix(vec3(1., .74, .42), vTint, .18 + .6 * vInfo.z) * (.3 + .55 * r) * side;
    c += vTint * smoothstep(.07, 0., vSize.y - vAt.y) * .7; // a lit edge along the roof carries the score's colour
  }
  c += vTint * on * .13; c += vTint * vInfo.z * (.10 + .08 * sin(uTime * 2.4));
  gl_FragColor = vec4(mix(c, uAir, smoothstep(uFog, uFog * 1.75, vFar)), 1.);
}`;
const GROUND_V = 'varying vec2 vAt; varying float vFar; void main() { vec4 w = modelMatrix * vec4(position, 1.); vAt = w.xz; vec4 eye = viewMatrix * w; vFar = -eye.z; gl_Position = projectionMatrix * eye; }';
const GROUND_F = `
precision highp float;
varying vec2 vAt; varying float vFar; uniform vec4 uArea[${MAX}]; uniform vec3 uTint[${MAX}]; uniform float uPing[${MAX}]; uniform float uTime, uHover, uFog; uniform vec3 uAir; uniform int uCount;
float line(float v, float w) { float d = abs(fract(v - .5) - .5) / fwidth(v); return 1. - min(d / w, 1.); }
void main() {
  vec3 c = vec3(.022, .054, .098); c += vec3(.05, .14, .17) * max(line(vAt.x / 3.5, 1.2), line(vAt.y / 3.5, 1.2)) * .55;
  for (int i = 0; i < ${MAX}; i++) {
    if (i >= uCount) break;
    vec2 d = vAt - uArea[i].xy; float l = length(d); float on = step(abs(uHover - float(i)), .5);
    c += uTint[i] * exp(-l * l / 3.6) * (.13 + .22 * on + .5 * uArea[i].w);
    float ring = uPing[i]; // -1 when nothing was measured lately
    if (ring >= 0.) { float r = ring * 7.5; c += uTint[i] * smoothstep(.16, 0., abs(l - r)) * (1. - ring) * 1.3; c += uTint[i] * step(l, r) * smoothstep(r - 2.2, r, l) * (1. - ring) * .22; }
  }
  gl_FragColor = vec4(mix(c, uAir, smoothstep(uFog, uFog * 1.75, vFar)), 1.);
}`;
const RAIN_V = 'attribute float aSeed, aEnd; uniform float uTime; varying float vA; void main() { vec3 p = position; float y = 7. - mod(aSeed * 7. + uTime * (7. + 4. * aSeed), 7.); p.y = y + aEnd * .42; p.x += aEnd * .05; vA = smoothstep(0., 1.2, y) * .42; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.); }';
const RAIN_F = 'precision mediump float; varying float vA; void main() { gl_FragColor = vec4(.70, .84, .95, vA); }';
const AIR = new THREE.Color('#0a192c').convertLinearToSRGB(); AIR.setRGB(10 / 255, 25 / 255, 44 / 255);
const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]; };

function World({ plan, city, hover, setHover, onOpen, labels, ping, seen, onReady }) {
  const { areas, buildings, cities } = plan;
  const invalidate = useThree((s) => s.invalidate);
  const towers = useRef(null); const tower = useRef(null); const ground = useRef(null); const drops = useRef(null);
  const view = useRef(null); const pings = useRef(new Map()); const calm = useMemo(() => still(), []);

  const [tint, size, info] = useMemo(() => {
    const t = new Float32Array(buildings.length * 3); const s = new Float32Array(buildings.length * 3); const f = new Float32Array(buildings.length * 3);
    buildings.forEach((b, i) => { t.set(rgb(areas[b.area].colour), i * 3); s.set([b.w, b.h, b.w], i * 3); f.set([b.area, b.seed, areas[b.area].disrupted ? 1 : 0], i * 3); });
    return [t, s, f];
  }, [areas, buildings]);
  const rain = useMemo(() => {
    const wet = areas.filter((a) => a.disrupted && (a.signals.weather ?? 0) >= 40); const n = 150; const at = new Float32Array(wet.length * n * 6); const seed = new Float32Array(wet.length * n * 2); const end = new Float32Array(wet.length * n * 2);
    wet.forEach((a, k) => { for (let i = 0; i < n; i += 1) { const j = k * n + i; const g = i * 2.39996; const r = Math.sqrt(i / n) * 2.5; const p = [a.x + Math.cos(g) * r, 0, a.z + Math.sin(g) * r]; at.set([...p, ...p], j * 6); seed.fill(((i * 37) % n) / n, j * 2, j * 2 + 2); end[j * 2 + 1] = 1; } });
    return wet.length ? { key: wet.map((a) => a.pincode).join(), at, seed, end } : null;
  }, [areas]);
  const uniforms = useMemo(() => ({ uTime: { value: 0 }, uHover: { value: -1 }, uFog: { value: 60 }, uAir: { value: AIR } }), []);
  const floor = useMemo(() => ({ ...uniforms, uCount: { value: 0 }, uArea: { value: Array.from({ length: MAX }, () => new THREE.Vector4()) }, uTint: { value: Array.from({ length: MAX }, () => new THREE.Vector3()) }, uPing: { value: new Float32Array(MAX).fill(-1) } }), [uniforms]);
  const wetness = useMemo(() => ({ uTime: uniforms.uTime }), [uniforms]);

  useLayoutEffect(() => {
    const m = new THREE.Matrix4(); buildings.forEach((b, i) => towers.current.setMatrixAt(i, m.makeScale(b.w, b.h, b.w).setPosition(b.x, b.h / 2, b.z)));
    towers.current.instanceMatrix.needsUpdate = true; towers.current.computeBoundingSphere(); invalidate();
  }, [buildings, invalidate]);
  useEffect(() => { if (ping && !calm) { pings.current.set(ping.pincode, null); invalidate(); } }, [ping, calm, invalidate]);
  useEffect(() => { invalidate(); }, [city, hover, seen, areas, labels, invalidate]);
  useEffect(() => { onReady(); }, [onReady]);

  useFrame((state, passed) => {
    const dt = Math.min(0.05, passed); const now = state.clock.elapsedTime; const { camera, pointer, size: box } = state; const wide = box.width / box.height;
    const home = cities.find((c) => c.name === city); const everything = cities.length > 2 ? 45 : 27; const far = (home ? 21 : everything) * Math.max(1, 1.45 / wide);
    const goal = { x: home?.x ?? 0, z: home?.z ?? 0, far, up: home ? 0.085 : -0.012, fog: home ? 0.96 : 1.2, // zoomed in, the blocks sit lower, clear of the words above
      px: calm ? 0 : pointer.x * 1.6, py: calm ? 0 : pointer.y * 0.8 };
    view.current ??= calm ? { ...goal } : { ...goal, far: far * 1.35 }; const v = view.current; let moving = false;
    for (const k of Object.keys(goal)) { const gap = goal[k] - v[k]; if (Math.abs(gap) > 0.004) { v[k] += calm ? gap : gap * (1 - Math.exp(-dt * 4)); moving = true; } }
    camera.position.set(v.x + v.px, v.far * 0.52 + v.py, v.z + v.far * 0.86); camera.lookAt(v.x, 0, v.z - v.far * v.up); camera.updateMatrixWorld();

    const t = tower.current.uniforms; t.uTime.value = calm ? 0 : now; t.uHover.value = hover; t.uFog.value = v.far * v.fog;
    const g = ground.current.uniforms; g.uTime.value = t.uTime.value; g.uHover.value = hover; g.uFog.value = t.uFog.value; g.uCount.value = Math.min(MAX, areas.length); if (drops.current) drops.current.uniforms.uTime.value = t.uTime.value;
    let busy = false;
    areas.slice(0, MAX).forEach((a, i) => {
      g.uArea.value[i].set(a.x, a.z, a.score ?? 0, a.disrupted ? 1 : 0); g.uTint.value[i].set(...rgb(a.colour));
      if (pings.current.get(a.pincode) === null) pings.current.set(a.pincode, now);
      let ring = pings.current.has(a.pincode) ? (now - pings.current.get(a.pincode)) / PING : 2; if (ring > 1) pings.current.delete(a.pincode);
      if (ring > 1 && a.disrupted && !calm) ring = (now % PING) / PING; // an open disruption keeps sending rings until it is over
      g.uPing.value[i] = ring > 1 ? -1 : ring; busy ||= ring <= 1;
    });

    const spot = new THREE.Vector3();
    labels.current.forEach((el, key) => { const at = key.startsWith('c:') ? cities.find((c) => `c:${c.name}` === key) : areas.find((a) => a.pincode === key); if (!at || !el) return; spot.set(at.x, key.startsWith('c:') ? 0 : 3.1, at.z + (key.startsWith('c:') ? 6.1 : 0)).project(camera); el.style.transform = `translate(${((spot.x + 1) / 2) * box.width}px, ${((1 - spot.y) / 2) * box.height}px) translate(-50%, -50%)`; });
    if (seen && (moving || busy)) state.invalidate(); // nothing is drawn while nothing changes
  });

  return (
    <>
      <mesh rotation-x={-Math.PI / 2}><planeGeometry args={[160, 160]} /><shaderMaterial ref={ground} vertexShader={GROUND_V} fragmentShader={GROUND_F} uniforms={floor} /></mesh>
      <instancedMesh key={buildings.length} ref={towers} args={[undefined, undefined, buildings.length]}>
        <boxGeometry><instancedBufferAttribute attach="attributes-aTint" args={[tint, 3]} /><instancedBufferAttribute attach="attributes-aSize" args={[size, 3]} /><instancedBufferAttribute attach="attributes-aInfo" args={[info, 3]} /></boxGeometry>
        <shaderMaterial ref={tower} vertexShader={TOWER_V} fragmentShader={TOWER_F} uniforms={uniforms} />
      </instancedMesh>
      {rain && <lineSegments key={rain.key} frustumCulled={false}><bufferGeometry><bufferAttribute attach="attributes-position" args={[rain.at, 3]} /><bufferAttribute attach="attributes-aSeed" args={[rain.seed, 1]} /><bufferAttribute attach="attributes-aEnd" args={[rain.end, 1]} /></bufferGeometry><shaderMaterial ref={drops} vertexShader={RAIN_V} fragmentShader={RAIN_F} uniforms={wetness} transparent depthWrite={false} /></lineSegments>}
      {/* Unseen boxes catch the pointer, so a gap between two buildings still counts as the area. */}
      {areas.map((a, i) => <mesh key={a.pincode} position={[a.x, 1.2, a.z]} onPointerOver={(e) => { e.stopPropagation(); setHover(i); }} onPointerOut={() => setHover(-1)} onClick={(e) => { if (e.delta < 6) { e.stopPropagation(); onOpen(a.pincode); } }}><boxGeometry args={[3.6, 2.6, 3.6]} /><meshBasicMaterial transparent opacity={0} depthWrite={false} colorWrite={false} /></mesh>)}
    </>
  );
}

export default function City3D(props) {
  const { hover, setHover, areas } = { ...props, areas: props.plan.areas };
  return (
    <Canvas className="city-canvas" flat linear frameloop="demand" dpr={[1, 1.75]} camera={{ fov: 30, near: 1, far: 220 }} gl={{ antialias: true, powerPreference: 'low-power' }} style={{ cursor: areas[hover] ? 'pointer' : 'default' }}
      onPointerLeave={() => setHover(-1)} onCreated={({ gl }) => gl.setClearColor(AIR)} aria-hidden="true">
      <World {...props} />
    </Canvas>
  );
}
