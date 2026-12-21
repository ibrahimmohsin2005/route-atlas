import { MathUtils, Quaternion, Vector3 } from 'three'
import type { RefObject } from 'react'
import type { Airport } from '../types'
import { airportVector } from './geography'
import type { Overlay } from './RouteOverlay'
import './discovery.css'

export type Cursor = { x: number; y: number; touch: boolean }
type CatalogPoint = { airport: Airport; point: Vector3 }
type ProjectedAirport = { airport: Airport; x: number; y: number; distance: number }
export const PICK_RADIUS = 22
const DOT_LIMIT = 18
const scratch = new Vector3()

export function catalogPoints(airports: Airport[]): CatalogPoint[] {
  return airports.map((airport) => ({ airport, point: airportVector(airport) }))
}

export function findNearby(
  catalog: CatalogPoint[], overlay: Overlay, cursor: Cursor | null,
  rotation: Quaternion, zoom: number, width: number, height: number,
): ProjectedAirport[] {
  const radius = Math.min(width, height) * 0.48 * zoom
  if (!cursor || (cursor.x - width / 2) ** 2 + (cursor.y - height / 2) ** 2 > radius ** 2) return []
  const reach = cursor.touch ? PICK_RADIUS : MathUtils.clamp(Math.min(width, height) * 0.115, 40, 90)
  const markerPadding = cursor.touch ? 18 : 13
  // Re-clicking the origin must not silently select a different airport in the same city.
  const origin = overlay.markers.find((marker) => marker.kind === 'prediction')
  let originDistance = Infinity
  if (origin) {
    scratch.copy(origin.point).applyQuaternion(rotation)
    if (scratch.z > 0.025) originDistance = Math.hypot(
      width / 2 + scratch.x * radius - cursor.x, height / 2 - scratch.y * radius - cursor.y,
    )
  }
  const markers = overlay.markers.flatMap(({ point, kind }) => {
    if (kind === 'prediction') return []
    scratch.copy(point).applyQuaternion(rotation)
    return scratch.z > 0.025 ? [{ x: width / 2 + scratch.x * radius, y: height / 2 - scratch.y * radius }] : []
  })
  const nearby: ProjectedAirport[] = []
  for (const { airport, point } of catalog) {
    if (airport.id === origin?.airport.id) continue
    scratch.copy(point).applyQuaternion(rotation)
    if (scratch.z <= 0.025) continue
    const x = width / 2 + scratch.x * radius
    const y = height / 2 - scratch.y * radius
    if (x < 6 || y < 6 || x > width - 6 || y > height - 6) continue
    const distance = Math.hypot(x - cursor.x, y - cursor.y)
    if (distance > reach || markers.some((marker) => Math.hypot(x - marker.x, y - marker.y) < markerPadding)) continue
    nearby.push({ airport, x, y, distance })
  }

  if (originDistance <= PICK_RADIUS && !nearby.some(airport => airport.distance < originDistance)) return []
  nearby.sort((a, b) => a.distance - b.distance)
  const spaced: ProjectedAirport[] = []
  for (const airport of nearby) {
    if (spaced.some((dot) => Math.hypot(dot.x - airport.x, dot.y - airport.y) < 15)) continue
    spaced.push(airport)
    if (spaced.length === DOT_LIMIT) break
  }
  return spaced
}

// A single path hints at selectable airports before the first pick, including on touch screens.
// Choose at most one point per screen cell so busy hubs do not obscure the Earth.
export function paintOverview(
  path: SVGPathElement | null, catalog: CatalogPoint[], rotation: Quaternion, zoom: number,
  width: number, height: number,
) {
  if (!path) return
  const radius = Math.min(width, height) * 0.48 * zoom
  const occupied = new Set<number>()
  const cell = MathUtils.clamp(radius / 11, 17, 30)
  const columns = Math.ceil(width / cell)
  let d = ''
  for (const { point } of catalog) {
    scratch.copy(point).applyQuaternion(rotation)
    if (scratch.z < 0.19) continue
    const x = width / 2 + scratch.x * radius
    const y = height / 2 - scratch.y * radius
    if (x < 6 || x > width-6 || y < 6 || y > height-6) continue
    const key = Math.floor(y / cell) * columns + Math.floor(x / cell)
    if (occupied.has(key)) continue
    occupied.add(key)
    d += `M${x.toFixed(1)} ${y.toFixed(1)}h.01`
  }
  if (path.getAttribute('d') !== d) path.setAttribute('d', d)
}

export function paintDiscovery(
  layer: HTMLDivElement | null, nearby: ProjectedAirport[], width: number, height: number, cue: string,
) {
  if (!layer) return
  const dots = layer.children[0] as HTMLDivElement
  const tooltip = layer.children[1] as HTMLDivElement
  const nearest = nearby[0]?.distance <= PICK_RADIUS ? nearby[0] : undefined
  for (let index = 0; index < dots.children.length; index++) {
    const element = dots.children[index] as HTMLSpanElement
    const dot = nearby[index]
    if (dot) element.style.transform = `translate3d(${dot.x}px, ${dot.y}px, 0)`
    element.style.opacity = dot ? String(dot === nearest ? 1 : Math.max(0.25, 1 - dot.distance / 115)) : '0'
  }
  layer.toggleAttribute('data-pickable', Boolean(nearest))
  if (!nearest) return
  const { airport, x, y } = nearest
  const content = [airport.code, airport.city, airport.name, cue]
  for (let index = 0; index < content.length; index++) {
    const element = tooltip.children[index]
    if (element.textContent !== content[index]) element.textContent = content[index]
  }
  const tooltipWidth = Math.min(224, width - 16)
  const left = MathUtils.clamp(
    x + tooltipWidth + 23 > width ? x - tooltipWidth - 15 : x + 15,
    8, width - tooltipWidth - 8,
  )
  const above = y > height - 154
  tooltip.style.width = `${tooltipWidth}px`
  tooltip.style.transform = `translate3d(${left}px, ${above ? y - 14 : y + 15}px, 0) translateY(${above ? '-100%' : '0'})`
}

export function Discovery({ layer, overview }: { layer: RefObject<HTMLDivElement | null>; overview: boolean }) {
  return (
    <div ref={layer} className="atlas-discovery" aria-hidden="true">
      <div>
        {Array.from({ length: DOT_LIMIT }, (_, index) => <span key={index} className="atlas-discovery-dot" />)}
      </div>
      <div className="atlas-discovery-tooltip">
        <strong /><span /><span /><small />
      </div>
      {overview && <svg className="airport-constellation"><path /></svg>}
    </div>
  )
}
