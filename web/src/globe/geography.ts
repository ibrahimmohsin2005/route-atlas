import { MathUtils, Matrix4, Quaternion, Vector3 } from 'three'
import type { Airport } from '../types'

const NORTH = new Vector3(0, 1, 0)
const FRONT = new Vector3(0, 0, 1)
const CENTER = new Vector3()
const FACING = new Matrix4()

export function airportVector({ lat, lon }: Pick<Airport, 'lat' | 'lon'>) {
  const latitude = MathUtils.degToRad(lat)
  const longitude = MathUtils.degToRad(lon)
  const cos = Math.cos(latitude)
  // Match Three.js SphereGeometry UVs: the antimeridian is the texture seam.
  return new Vector3(cos * Math.cos(longitude), Math.sin(latitude), -cos * Math.sin(longitude))
}

export function greatCircle(start: Vector3, end: Vector3) {
  const dot = MathUtils.clamp(start.dot(end), -1, 1)
  const perpendicular = end.clone().addScaledVector(start, -dot)
  const distance = Math.atan2(perpendicular.length(), dot)
  if (perpendicular.lengthSq() < 1e-18) {
    perpendicular.crossVectors(Math.abs(start.y) < 0.9 ? NORTH : FRONT, start)
  }
  perpendicular.normalize()
  return {
    distance,
    point(t: number, height = 0) {
      if (t === 0) return start.clone()
      if (t === 1) return end.clone()
      const arc = Math.sin(Math.PI * t) ** 1.22
      return start.clone().multiplyScalar(Math.cos(distance * t))
        .addScaledVector(perpendicular, Math.sin(distance * t))
        .multiplyScalar(1 + height * arc)
    },
  }
}

export function viewFacing(direction: Vector3) {
  FACING.lookAt(direction, CENTER, Math.abs(direction.y) > 0.9999 ? FRONT : NORTH)
  return new Quaternion().setFromRotationMatrix(FACING).invert()
}

export function routeView(origin: Airport, destination: Airport) {
  const circle = greatCircle(airportVector(origin), airportVector(destination))
  const midpoint = circle.point(0.5)
  const latitude = Math.asin(MathUtils.clamp(midpoint.y, -1, 1))
  const longitude = Math.atan2(-midpoint.z, midpoint.x)
  // A slightly more equatorial viewpoint leaves room above the arcs and
  // separates the two elevations in projection.
  const offset = Math.min(27, Math.max(0, (Math.PI - circle.distance) * 20))
  const latitudeDegrees = MathUtils.radToDeg(latitude)
  return viewFacing(airportVector({
    lat: latitudeDegrees - (latitudeDegrees < -12 ? -offset : offset),
    lon: MathUtils.radToDeg(longitude),
  }))
}
