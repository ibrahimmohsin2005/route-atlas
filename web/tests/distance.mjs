import assert from 'node:assert/strict'
import { test } from 'node:test'
import { distanceKm, formatDistance } from '../src/distance.ts'

test('great-circle distances cover coincident, quarter-circle and antipodal points', () => {
  const prime = { lat: 0, lon: 0 }
  assert.equal(distanceKm(prime, prime), 0)
  assert.ok(Math.abs(distanceKm(prime, { lat: 0, lon: 90 }) - 10007.5572) < 0.0001)
  assert.ok(Math.abs(distanceKm(prime, { lat: 0, lon: 180 }) - 20015.1144) < 0.0001)
})

test('distance takes the short path across the date line in both directions', () => {
  const a = { lat: 0, lon: 179 }
  const b = { lat: 0, lon: -179 }
  assert.equal(distanceKm(a, b), distanceKm(b, a))
  assert.ok(Math.abs(distanceKm(a, b) - 222.39016) < 0.0001)
})

test('formatted distances convert units and use English grouping', () => {
  assert.equal(formatDistance(1852, 'km'), '1,852 km')
  assert.equal(formatDistance(1852, 'nmi'), '1,000 nmi')
  assert.equal(formatDistance(1609.344, 'mi'), '1,000 mi')
  assert.equal(formatDistance(0.65, 'km'), '0.65 km')
})
