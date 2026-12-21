import type { Airport } from './types'

export type DistanceUnit = 'km' | 'mi' | 'nmi'

const earthRadiusKm = 6371.0088
const radians = Math.PI / 180
const kmPerUnit = { km: 1, mi: 1.609344, nmi: 1.852 }
const wholeDistance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const shortDistance = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })

export function distanceKm(a: Pick<Airport, 'lat' | 'lon'>, b: Pick<Airport, 'lat' | 'lon'>): number {
  const latA = a.lat * radians
  const latB = b.lat * radians
  const halfLat = (b.lat - a.lat) * radians / 2
  const halfLon = (b.lon - a.lon) * radians / 2
  const haversine = Math.sin(halfLat) ** 2 + Math.cos(latA) * Math.cos(latB) * Math.sin(halfLon) ** 2
  return 2 * earthRadiusKm * Math.asin(Math.sqrt(Math.min(1, Math.max(0, haversine))))
}

export function formatDistance(km: number, unit: DistanceUnit): string {
  const value = km / kmPerUnit[unit]
  const formatter = value < 1 ? shortDistance : wholeDistance
  return `${formatter.format(value)} ${unit}`
}
