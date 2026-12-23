import { expect, test } from 'vitest';
import { toLatLng } from '../lib/geo';

test('a known landmark keeps latitude and longitude the right way round', () => {
  // Great Pyramid of Giza as the backend would send it: [longitude, latitude].
  const [lat, lng] = toLatLng([31.1342, 29.9792]);
  expect(lat).toBeCloseTo(29.9792);
  expect(lng).toBeCloseTo(31.1342);
});
