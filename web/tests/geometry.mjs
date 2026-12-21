import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Vector3 } from 'three'
import { airportVector, greatCircle, routeView, viewFacing } from '../src/globe/geography.ts'

const ord = { lat: 41.9786, lon: -87.9048 }
const lhr = { lat: 51.4706, lon: -0.4619 }
const sea = { lat: 47.449, lon: -122.309 }
const hnd = { lat: 35.5494, lon: 139.7798 }

test('coordinates follow the texture seam, equator and north pole', () => {
  assert(airportVector({ lat: 0, lon: 0 }).distanceTo(new Vector3(1, 0, 0)) < 1e-12)
  assert(airportVector({ lat: 0, lon: 90 }).distanceTo(new Vector3(0, 0, -1)) < 1e-12)
  assert(airportVector({ lat: 90, lon: 47 }).distanceTo(new Vector3(0, 1, 0)) < 1e-12)
  assert(airportVector({ lat: 0, lon: 180 }).distanceTo(airportVector({ lat: 0, lon: -180 })) < 1e-12)
})

test('date-line routes take the short path and reverse along the same curve', () => {
  const west = airportVector({ lat: 0, lon: 179 })
  const east = airportVector({ lat: 0, lon: -179 })
  const crossing = greatCircle(west, east)
  assert(Math.abs(crossing.distance - Math.PI / 90) < 1e-12)
  assert(crossing.point(0.5).x < -0.999)
  assert(crossing.point(0.25, 0.08).distanceTo(greatCircle(east, west).point(0.75, 0.08)) < 1e-12)
})

test('arc ends touch the surface, with finite lifted samples for degenerate pairs', () => {
  const start = airportVector(sea)
  const ends = [start, start.clone().negate(), airportVector({ lat: -47.4490001, lon: 57.6910001 })]
  for (const end of ends) {
    const circle = greatCircle(start, end)
    assert.deepEqual(circle.point(0, 0.22), start)
    assert.deepEqual(circle.point(1, 0.22), end)
    assert(Math.abs(circle.point(0.5, 0.22).length() - 1.22) < 1e-12)
    for (let i = 1; i < 100; i += 1) {
      assert(circle.point(i / 100).toArray().every(Number.isFinite))
    }
  }
})

test('route centering keeps key transoceanic overlays inside a 320 px stage', () => {
  const radius = 320 * 0.48
  for (const [origin, destination] of [[ord, lhr], [sea, hnd]]) {
    const rotation = routeView(origin, destination)
    const start = airportVector(origin)
    const end = airportVector(destination)
    const circle = greatCircle(start, end)
    const [upper, lower, left, right] = [circle.point(0.5, 0.206), circle.point(0.5, 0.077), start, end]
      .map((point) => point.applyQuaternion(rotation))
    assert(Math.abs(upper.y - lower.y) * radius > 5)
    for (const point of [left, right, upper, lower]) {
      assert(point.z > 0.2)
      assert(Math.abs(point.x * radius) < 150)
      assert(Math.abs(point.y * radius) < 140)
    }
  }
})

test('airport fly-to centers the requested coordinates, including a pole', () => {
  for (const airport of [ord, hnd, { lat: 90, lon: 0 }, { lat: -90, lon: 180 }]) {
    const direction = airportVector(airport)
    assert(direction.clone().applyQuaternion(viewFacing(direction)).distanceTo(new Vector3(0, 0, 1)) < 1e-12)
  }
})
