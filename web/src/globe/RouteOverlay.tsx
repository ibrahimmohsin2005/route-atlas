import { useState } from 'react'
import type { MutableRefObject } from 'react'
import { MathUtils, Quaternion, Vector3 } from 'three'
import { formatLatency, formatScore, modelNames } from '../api'
import { distanceKm, formatDistance } from '../distance'
import type { Airport, GlobeProps, ModelId, ModelResult } from '../types'
import { airportVector, greatCircle } from './geography'
import './measurement.css'

type Marker = { key: string; point: Vector3; kind: 'endpoint' | 'partner' | 'shared' | 'measurement' | 'prediction'; airport: Airport }
type Arc = { key: string; points: Vector3[]; crest: Vector3; kind: ModelId | 'guide' | 'shared' | 'measurement' }
export type Overlay = { markers: Marker[]; arcs: Arc[] }
export type OverlayElements = MutableRefObject<Map<string, HTMLElement | SVGElement>>

const samples = 128

export function buildOverlay({ origin, destination, partners, comparison, showShared, measurement, prediction }: GlobeProps): Overlay {
  if (prediction) {
    return {
      markers: prediction.map((airport) => ({
        key: `prediction-${airport.id}`, point: airportVector(airport), kind: 'prediction', airport,
      })),
      arcs: [],
    }
  }
  if (measurement) {
    const markers = measurement.map((airport): Marker => ({
      key: `measurement-${airport.id}`, point: airportVector(airport), kind: 'measurement', airport,
    }))
    const [start, end] = markers
    if (!start || !end) return { markers, arcs: [] }
    const circle = greatCircle(start.point, end.point)
    return {
      markers,
      arcs: [{
        key: `measure-${start.airport.id}-${end.airport.id}`,
        kind: 'measurement',
        crest: circle.point(0.5),
        points: Array.from({ length: samples + 1 }, (_, index) => circle.point(index / samples)),
      }],
    }
  }
  const markers: Marker[] = [origin, destination].map((airport, index) => ({
    key: `endpoint-${index}`, point: airportVector(airport), kind: 'endpoint', airport,
  }))
  for (const airport of partners) {
    if (airport.id !== origin.id && airport.id !== destination.id) {
      markers.push({ key: `partner-${airport.id}`, point: airportVector(airport), kind: 'partner', airport })
    }
  }
  const arcs: Arc[] = []
  function addArc(key: string, kind: Arc['kind'], from: Vector3, to: Vector3, modelHeight: number) {
    const circle = greatCircle(from, to)
    const height = modelHeight * MathUtils.clamp(circle.distance / 0.95, 0.62, 1.4)
    arcs.push({
      key, kind, crest: circle.point(0.5, height),
      points: Array.from({ length: samples + 1 }, (_, index) => circle.point(index / samples, height)),
    })
  }
  const [start, end] = markers
  if (comparison) {
    addArc('seal', 'seal', start.point, end.point, 0.077)
    addArc('walkpool', 'walkpool', start.point, end.point, 0.206)
    if (showShared) {
      for (const airport of comparison.shared.slice(0, 3)) {
        const point = airportVector(airport)
        markers.push({ key: `shared-${airport.id}`, point, kind: 'shared', airport })
        addArc(`spoke-${airport.id}-0`, 'shared', start.point, point, 0.018)
        addArc(`spoke-${airport.id}-1`, 'shared', end.point, point, 0.018)
      }
    }
  } else {
    addArc('guide', 'guide', start.point, end.point, 0.052)
  }
  return { markers, arcs }
}

export function paintOverlay(
  elements: Map<string, HTMLElement | SVGElement>, overlay: Overlay,
  rotation: Quaternion, zoom: number, width: number, height: number, progress: number,
) {
  const radius = Math.min(width, height) * 0.48 * zoom
  const scratch = new Vector3()
  function pixel(point: Vector3) {
    scratch.copy(point).applyQuaternion(rotation)
    return {
      x: width / 2 + scratch.x * radius,
      y: height / 2 - scratch.y * radius,
      onSurface: scratch.z > 0.025,
      visible: scratch.z >= 0 || scratch.x ** 2 + scratch.y ** 2 >= 0.9999,
    }
  }

  function place(key: string, x: number, y: number, visible: boolean) {
    const element = elements.get(key) as HTMLElement | undefined
    if (!element) return undefined
    const show = visible && x > 6 && x < width - 6 && y > 6 && y < height - 6
    if (element.hidden === show) element.hidden = !show
    if (show) {
      element.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0)`
      return element
    }
  }

  const start = overlay.markers[0] && pixel(overlay.markers[0].point)
  const end = overlay.markers[1] && pixel(overlay.markers[1].point)
  const short = start && end && Math.hypot(start.x - end.x, start.y - end.y) < 140
  const walkpool = overlay.arcs.find(arc => arc.kind === 'walkpool')
  // On short routes both scores share a row. Keep both airport names on the opposite side.
  const scoresBelow = walkpool && pixel(walkpool.crest).y > height / 2
  for (const marker of overlay.markers) {
    const point = pixel(marker.point)
    const element = place(marker.key, point.x, point.y, point.onSurface)
    if (element && (marker.kind === 'endpoint' || marker.kind === 'measurement' || marker.kind === 'prediction')) {
      const left = start && end && (marker === overlay.markers[0] ? start.x <= end.x : start.x > end.x)
      const cityCharacterWidth = MathUtils.clamp(width * 0.0055, 5.6, 7.7)
      const labelWidth = MathUtils.clamp(marker.airport.city.length * cityCharacterWidth + 5, 45, Math.min(132, width * 0.26))
      const labelSpace = labelWidth + 14
      const putLeft = (left && point.x > labelSpace) || point.x > width - labelSpace
      const available = (putLeft ? point.x : width - point.x) - 14
      element.dataset.side = putLeft ? 'left' : 'right'
      element.style.setProperty('--atlas-marker-label-width', `${Math.min(132, width * 0.26, available)}px`)
      const above = marker.kind === 'endpoint' && short && scoresBelow && point.y > 50
      element.dataset.level = point.y > height - 44 || above ? 'above' : 'below'
    }
  }

  for (const arc of overlay.arcs) {
    const path = elements.get(arc.key)
    const showAll = arc.kind === 'guide' || arc.kind === 'shared' || arc.kind === 'measurement' || progress >= 1
    let shape = ''
    let penDown = false
    for (let index = 0; index <= samples; index += 1) {
      const point = pixel(arc.points[index])
      const t = index / samples
      const drawn = showAll || t <= progress / 2 || t >= 1 - progress / 2
      if ((arc.kind === 'measurement' ? point.onSurface : point.visible) && drawn) {
        shape += `${penDown ? 'L' : 'M'}${point.x.toFixed(2)},${point.y.toFixed(2)}`
        penDown = true
      } else {
        penDown = false
      }
    }
    path?.setAttribute('d', shape)
    if (arc.kind === 'measurement') {
      const midpoint = pixel(arc.crest)
      const x = MathUtils.clamp(midpoint.x, 56, width - 56)
      const y = Math.max(30, midpoint.y - 11)
      const visible = midpoint.onSurface && Math.abs(x - midpoint.x) < 56 && midpoint.y >= 0 && midpoint.y <= height
      place('measurement-distance', x, y, visible)
    }
  }

  const seal = overlay.arcs.find((arc) => arc.kind === 'seal')
  if (!seal || !walkpool || !start || !end) return
  const low = pixel(seal.crest)
  const high = pixel(walkpool.crest)
  const yDirection = high.y <= low.y ? -1 : 1
  const lowY = MathUtils.clamp(low.y - yDirection * 19, 16, height - 16)
  const highY = MathUtils.clamp(high.y + yDirection * 19, 16, height - 16)
  const sideBySide = short || Math.abs(lowY - highY) < 30
  const labelMargin = width < 400 ? 55 : 67
  const halfGap = width < 400 ? 53 : 62
  const centerX = MathUtils.clamp((low.x + high.x) / 2, labelMargin + halfGap, width - labelMargin - halfGap)
  const row = scoresBelow ? Math.max(high.y + 27, start.y + 24, end.y + 24)
    : Math.min(high.y - 27, start.y - 24, end.y - 24)
  const sharedY = MathUtils.clamp(row, 16, height - 26)
  for (const [kind, point, direction] of [['seal', low, -yDirection], ['walkpool', high, yDirection]] as const) {
    const labelX = sideBySide
      ? centerX + (kind === 'seal' ? -halfGap : halfGap)
      : MathUtils.clamp(point.x, labelMargin, width - labelMargin)
    const labelY = sideBySide ? sharedY : MathUtils.clamp(point.y + direction * 19, 16, height - 16)
    const visible = point.visible && Math.abs(labelX - point.x) < 125 && Math.abs(labelY - point.y) < 115 && progress >= 0.98
    place(`label-${kind}`, labelX, labelY, visible)
    elements.get(`leader-${kind}`)?.setAttribute(
      'd', sideBySide && visible ? `M${point.x},${point.y}L${labelX},${labelY}` : '',
    )
  }
}

function ScoreLabel({ kind, result, elements }: {
  kind: ModelId; result: ModelResult; elements: OverlayElements
}) {
  const [open, setOpen] = useState(false)
  const score = formatScore(result.score)
  const timing = `${formatLatency(result.inference_ms)} inference`
  return (
    <button
      className="atlas-score"
      ref={(element) => { if (element) elements.current.set(`label-${kind}`, element); else elements.current.delete(`label-${kind}`) }}
      hidden
      type="button"
      data-open={open || undefined}
      aria-expanded={open}
      aria-label={`${modelNames[kind]} score ${score}. ${timing}`}
      onClick={() => setOpen(!open)}
    >
      <span className="atlas-score-content">
        {modelNames[kind]} <strong>{score}</strong>
        <span className="atlas-score-timing" aria-hidden="true">{timing}</span>
      </span>
    </button>
  )
}

export function RouteOverlay({ overlay, elements, props }: {
  overlay: Overlay; elements: OverlayElements; props: GlobeProps
}) {
  const comparison = props.measurement || props.prediction ? null : props.comparison
  const [first, second] = props.measurement ?? []
  return (
    <div className="atlas-overlays">
      <svg className="atlas-paths" aria-hidden="true">
        {overlay.arcs.map(({ key, kind }) => (
          <path
            key={key}
            ref={(element) => { if (element) elements.current.set(key, element); else elements.current.delete(key) }}
            className={`atlas-path atlas-path--${kind}`}
          />
        ))}
        {comparison && (['seal', 'walkpool'] as const).map((kind) => (
          <path
            key={kind}
            ref={(element) => { if (element) elements.current.set(`leader-${kind}`, element); else elements.current.delete(`leader-${kind}`) }}
            className="atlas-leader"
          />
        ))}
      </svg>
      {overlay.markers.map(({ key, kind, airport }) => {
        const label = (
          <span className="atlas-marker-label">
            <strong>{airport.code}</strong>
            <small>{airport.city}</small>
          </span>
        )
        if (kind === 'prediction') {
          return (
            <div
              key={key}
              ref={(element) => { if (element) elements.current.set(key, element); else elements.current.delete(key) }}
              className="atlas-marker atlas-marker--prediction"
              hidden
              aria-hidden="true"
            >
              <span className="atlas-marker-dot" />
              {label}
            </div>
          )
        }
        const isMeasurement = kind === 'measurement'
        const inspect = kind !== 'partner' && !isMeasurement
        return (
          <button
            key={key}
            ref={(element) => { if (element) elements.current.set(key, element); else elements.current.delete(key) }}
            className={`atlas-marker atlas-marker--${kind}`}
            hidden
            type="button"
            title={kind === 'endpoint' ? `Inspect ${airport.name}` : `${airport.code} · ${airport.city}`}
            aria-label={`${isMeasurement ? 'Measure from' : inspect ? 'Inspect' : 'Select'} ${airport.code}, ${airport.name}`}
            onClick={() => {
              if (isMeasurement) props.onMeasure(airport)
              else if (inspect) props.onInspect(airport)
              else props.onSelectPartner(airport)
            }}
          >
            <span className="atlas-marker-dot" />
            {(kind === 'endpoint' || isMeasurement) && label}
          </button>
        )
      })}
      {first && second && (
        <div
          key={`distance-${first.id}-${second.id}`}
          className="atlas-measurement-badge"
          ref={(element) => {
            if (element) elements.current.set('measurement-distance', element)
            else elements.current.delete('measurement-distance')
          }}
          hidden
        >
          <span>{formatDistance(distanceKm(first, second), props.distanceUnit)}</span>
        </div>
      )}
      {comparison && (['seal', 'walkpool'] as const).map((kind) => (
        <ScoreLabel key={`${comparison.pair.join('-')}-${kind}`} kind={kind} result={comparison.models[kind]} elements={elements} />
      ))}
    </div>
  )
}
