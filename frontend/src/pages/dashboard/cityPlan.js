import { severity } from '../../utils/format';

const DISTRICT = 14.6; const BLOCK = 3.5; const PLOT = 0.62;
const FIVE = [[-1, -1], [1, -1], [0, 0], [-1, 1], [1, 1]];
const rand = (seed) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const grid = (i, n) => { const side = Math.ceil(Math.sqrt(n)); return [(i % side) - (side - 1) / 2, Math.floor(i / side) - (Math.ceil(n / side) - 1) / 2]; };

/**
 * Lays out the city from /zones and nothing else: a district per city, a block per area and a building per
 * registered worker. Colour is the area's score. Only the heights of single buildings are for looks.
 */
export function cityPlan(zones) {
  const names = [...new Set(zones.map((z) => z.city))].sort(); const cities = []; const areas = []; const buildings = [];
  names.forEach((name, c) => {
    const [cx, cz] = grid(c, names.length); const city = { name, x: cx * DISTRICT * 1.22, z: cz * DISTRICT }; cities.push(city);
    const mine = zones.filter((z) => z.city === name).sort((a, b) => a.pincode.localeCompare(b.pincode));
    mine.forEach((zone, i) => {
      const [ax, az] = mine.length === 5 ? FIVE[i] : grid(i, mine.length).map((v) => v * 1.3);
      const area = { ...zone, x: city.x + ax * BLOCK, z: city.z + az * BLOCK, colour: severity(zone.score)[1] }; const index = areas.push(area) - 1;
      const next = rand(Number(zone.pincode) || index + 1); const side = Math.max(1, Math.ceil(Math.sqrt(zone.workers)));
      const plot = Math.min(PLOT, (BLOCK * 1.05) / side); // a crowded area builds closer together instead of over its neighbour
      for (let b = 0; b < zone.workers; b += 1) {
        const [bx, bz] = grid(b, zone.workers); const middle = 1 - Math.hypot(bx, bz) / (side * 0.75); const h = 0.35 + next() * 0.9 + Math.max(0, middle) * 1.9 * next();
        buildings.push({ area: index, x: area.x + bx * plot, z: area.z + bz * plot, w: plot * (0.62 + next() * 0.2), h, seed: next() });
      }
    });
  });
  return { cities, areas, buildings };
}
