import { describe, expect, it } from 'vitest';
import { nextStop } from '../src/story/stops';

const STOPS = [0, 900, 1010, 2500];

describe('nextStop', () => {
  it('goes to the next picture and the one before', () => { expect(nextStop(STOPS, 900, 1)).toBe(1010); expect(nextStop(STOPS, 900, -1)).toBe(0); });
  it('from between two pictures, goes to the nearest one that way', () => { expect(nextStop(STOPS, 1400, 1)).toBe(2500); expect(nextStop(STOPS, 1400, -1)).toBe(1010); });
  it('does not get stuck on a stop the browser rounded', () => { expect(nextStop([0, 900.6, 1800], 900, 1)).toBe(1800); expect(nextStop([0, 899.4, 1800], 900, -1)).toBe(0); });
  it('has nowhere to go past either end', () => { expect(nextStop(STOPS, 2500, 1)).toBeNull(); expect(nextStop(STOPS, 0, -1)).toBeNull(); });
});
