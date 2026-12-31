import '@testing-library/jest-dom';
import { cleanup, configure } from '@testing-library/react';
import { server } from './server';
import { resetClients } from '../src/api/client';

configure({ asyncUtilTimeout: 5000 }); // pages load on demand, which takes over a second on a busy computer

// jsdom has no layout, map or live-stream support.
vi.mock('leaflet', () => {
  const layer = () => ({ addTo: vi.fn().mockReturnThis(), bindTooltip: vi.fn().mockReturnThis(), on: vi.fn().mockReturnThis(), clearLayers: vi.fn() });
  return { default: { map: vi.fn(() => ({ setView: vi.fn().mockReturnThis(), remove: vi.fn(), invalidateSize: vi.fn(), fitBounds: vi.fn(), on: vi.fn(), latLngToContainerPoint: () => ({ x: 0, y: 0 }) })), tileLayer: vi.fn(layer), circleMarker: vi.fn(layer), layerGroup: vi.fn(layer), marker: vi.fn(layer), divIcon: vi.fn((o) => o) } };
});
// Newer Node versions define an empty localStorage that hides the test browser's.
for (const name of ['localStorage', 'sessionStorage']) Object.defineProperty(globalThis, name, { value: globalThis.jsdom.window[name], configurable: true });
globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
globalThis.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} }); // less motion, so no waiting for animations
globalThis.EventSource = class { static all = []; constructor(url) { this.url = url; globalThis.EventSource.all.push(this); } addEventListener() {} close() { this.closed = true; } };
Element.prototype.scrollTo = () => {};

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'error' });
  // Node's fetch rejects the test browser's own kind of signal, so requests run without a time limit here. e2e/site.spec.js covers the limits.
  const real = globalThis.fetch;
  globalThis.fetch = (url, { signal: _, ...options } = {}) => real(url, options);
});
afterEach(() => { cleanup(); server.resetHandlers(); localStorage.clear(); sessionStorage.clear(); resetClients(); globalThis.EventSource.all = []; });
afterAll(() => server.close());
