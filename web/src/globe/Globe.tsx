import {
  Component, useEffect, useMemo, useRef, useState,
  type ReactNode, type RefObject,
} from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Group, MathUtils, OrthographicCamera, Quaternion, Vector3 } from 'three'
import type { GlobeProps } from '../types'
import { Atmosphere, Earth } from './Earth'
import { airportVector, greatCircle, routeView, viewFacing } from './geography'
import { buildOverlay, paintOverlay, RouteOverlay, type Overlay, type OverlayElements } from './RouteOverlay'
import { catalogPoints, Discovery, findNearby, paintDiscovery, paintOverview, PICK_RADIUS, type Cursor } from './Discovery'
import { NetworkOverlay, paintNetwork } from './NetworkOverlay'
import { buildNetwork } from './networkGeometry'
import './globe.css'

type View = { rotation: Quaternion; zoom: number }
type Flight = { from: View; to: View; start: number; duration: number }
const EMPTY_OVERLAY: Overlay = { markers: [], arcs: [] }
const X_AXIS = new Vector3(1, 0, 0)
const Y_AXIS = new Vector3(0, 1, 0)
const MOTION_QUERY = '(prefers-reduced-motion: reduce)'
const stars = Array.from({ length: 188 }, (_, index) => ({
  x: (index * 2671 + 75) % 2801 / 28.01,
  y: (index * 5987 + index * index * 37 + 911) % 9901 / 99.01,
  size: (index * 13) % 17 === 0 ? 0.72 : 0.44,
  opacity: 0.11 + (index * 2341 % 1009) / 3200,
}))

function GlobeScene({ props, overlay, elements, input, discovery, networkLayer, graph, onFail }: {
  props: GlobeProps; overlay: Overlay; elements: OverlayElements
  input: RefObject<HTMLDivElement | null>; discovery: RefObject<HTMLDivElement | null>
  networkLayer: RefObject<HTMLDivElement | null>; graph: ReturnType<typeof buildNetwork>; onFail: () => void
}) {
  const { invalidate, gl } = useThree()
  const cursor = useRef<Cursor | null>(null)
  const catalog = useMemo(() => catalogPoints(props.airports), [props.airports])
  const selection = useRef({ props, catalog, overlay })
  selection.current = { props, catalog, overlay }
  const measuring = props.measurement !== null
  const predicting = props.prediction !== null
  const networkMode = props.network?.mode
  const networkOrigin = props.network?.origin
  const networkDestination = props.network?.destination
  const discovering = networkMode === 'discover'
  const overview = networkMode ? discovering && !networkOrigin : predicting || (measuring && props.measurement!.length < 2)
  const group = useRef<Group>(null)
  const home = useMemo(() => routeView(props.origin, props.destination), [props.origin, props.destination])
  const networkHome = useMemo(() => {
    if (networkMode === 'discover') return networkOrigin ? viewFacing(airportVector(networkOrigin)) : home
    if (networkMode === 'explain') {
      const from = airportVector(networkOrigin ?? props.origin)
      const to = airportVector(networkDestination ?? props.destination)
      return viewFacing(greatCircle(from, to).point(0.5))
    }
    return null
  }, [networkMode, networkOrigin, networkDestination, home, props.origin, props.destination])
  const measureHome = useMemo(() => {
    const [a,b] = props.measurement ?? []
    if (!a) return null
    if (!b) return viewFacing(airportVector(a))
    return viewFacing(greatCircle(airportVector(a),airportVector(b)).point(0.5))
  }, [props.measurement])
  const view = useRef<View>({ rotation: home.clone(), zoom: 1 })
  const beforeNetwork = useRef<{ view: View; home: Quaternion } | null>(null)
  const networkStart = useRef(0)
  const beforePrediction = useRef<{ view: View; commit: number | undefined; home: Quaternion } | null>(null)
  const motion = useRef<{ flight: Flight | null; beforeInspect: View | null; beforeMeasure: View | null; measuredRoute: Quaternion | null; comparisonStart: number }>({
    flight: null, beforeInspect: null, beforeMeasure: null, measuredRoute: null, comparisonStart: 0,
  })
  const reduced = useRef(window.matchMedia(MOTION_QUERY).matches)

  useEffect(() => {
    const media = window.matchMedia(MOTION_QUERY)
    const update = () => { reduced.current = media.matches; invalidate() }
    media.addEventListener('change', update)
    const contextLost = (event: Event) => { event.preventDefault(); onFail() }
    gl.domElement.addEventListener('webglcontextlost', contextLost)
    return () => {
      media.removeEventListener('change', update)
      gl.domElement.removeEventListener('webglcontextlost', contextLost)
    }
  }, [gl, invalidate, onFail])

  useEffect(() => {
    if (networkMode || beforeNetwork.current || predicting || beforePrediction.current || view.current.rotation.angleTo(home) < 1e-6) return
    motion.current.flight = {
      from: { rotation: view.current.rotation.clone(), zoom: view.current.zoom },
      to: { rotation: home, zoom: view.current.zoom },
      start: performance.now(), duration: 750,
    }
    invalidate()
  }, [home, predicting, networkMode, invalidate])

  useEffect(() => {
    if (networkMode || beforeNetwork.current || measuring || predicting) return
    const previous = motion.current.beforeInspect
    if (!props.inspect && !previous) return
    const from = { rotation: view.current.rotation.clone(), zoom: view.current.zoom }
    if (props.inspect && !previous) motion.current.beforeInspect = from
    const to = props.inspect
      ? { rotation: viewFacing(airportVector(props.inspect)), zoom: 6.2 }
      : previous!
    if (!props.inspect) motion.current.beforeInspect = null
    motion.current.flight = { from, to, start: performance.now(), duration: props.inspect ? 1050 : 750 }
    invalidate()
  }, [props.inspect, measuring, predicting, networkMode, invalidate])

  useEffect(() => {
    const state = motion.current
    const from = { rotation: view.current.rotation.clone(), zoom: view.current.zoom }
    if (networkMode || beforeNetwork.current) return
    const measurement = props.measurement
    if (measurement === null) {
      if (!state.beforeMeasure || predicting) return
      // A benchmark shortcut can replace the comparison while the ruler is open.
      const to = state.measuredRoute === home ? state.beforeMeasure : { rotation: home, zoom: 1 }
      state.flight = { from, to, start: performance.now(), duration: 750 }
      state.measuredRoute = null
      state.beforeMeasure = null
    } else {
      if (!state.beforeMeasure) {
        state.measuredRoute = home
        state.beforeMeasure = beforePrediction.current?.view ?? state.beforeInspect ?? state.flight?.to ?? from
        if (state.beforeInspect) {
          state.flight = { from, to: state.beforeInspect, start: performance.now(), duration: 750 }
          state.beforeInspect = null
        }
      }
      if (measurement.length === 2) {
        state.flight = {
          from, to: { rotation: measureHome!, zoom: 1 },
          start: performance.now(), duration: 750,
        }
      }
    }
    invalidate()
  }, [props.measurement, measureHome, home, predicting, networkMode, invalidate])

  useEffect(() => {
    if (networkMode || beforeNetwork.current) return
    const previous = beforePrediction.current
    if (predicting && previous) return
    const from = { rotation: view.current.rotation.clone(), zoom: view.current.zoom }
    const state = motion.current
    if (predicting) {
      const restore = state.beforeMeasure ?? state.beforeInspect ?? from
      beforePrediction.current = { view: restore, commit: props.predictionCommit, home }
      state.flight = state.beforeInspect ? { from, to: restore, start: performance.now(), duration: 750 } : null
      state.beforeInspect = null
      state.beforeMeasure = null
      state.measuredRoute = null
    } else {
      if (!previous) return
      beforePrediction.current = null
      if (measuring || props.inspect) return
      const completed = previous.commit !== props.predictionCommit || previous.home !== home
      const to = completed ? { rotation: home, zoom: 1 } : previous.view
      state.flight = { from, to, start: performance.now(), duration: 750 }
    }
    invalidate()
  }, [predicting, measuring, props.inspect, props.predictionCommit, home, networkMode, invalidate])

  useEffect(() => {
    const state = motion.current
    const from = { rotation: view.current.rotation.clone(), zoom: view.current.zoom }
    if (networkHome) {
      if (!beforeNetwork.current) {
        const previous = beforePrediction.current
        beforeNetwork.current = {
          view: previous?.view ?? state.beforeMeasure ?? state.beforeInspect ?? state.flight?.to ?? from,
          home: previous?.home ?? state.measuredRoute ?? home,
        }
        beforePrediction.current = null
        state.beforeInspect = null
        state.beforeMeasure = null
        state.measuredRoute = null
      }
      state.flight = { from, to: { rotation: networkHome, zoom: 1 }, start: performance.now(), duration: 750 }
    } else {
      const previous = beforeNetwork.current
      if (!previous) return
      beforeNetwork.current = null
      const restore = previous.home === home ? previous.view : { rotation: home, zoom: 1 }
      if (measuring) {
        state.beforeMeasure = restore
        state.measuredRoute = home
      }
      if (predicting) beforePrediction.current = { view: restore, commit: props.predictionCommit, home }
      if (props.inspect) state.beforeInspect = restore
      const to = measuring && props.measurement?.length === 2 && measureHome
        ? { rotation: measureHome, zoom: 1 }
        : props.inspect ? { rotation: viewFacing(airportVector(props.inspect)), zoom: 6.2 } : restore
      state.flight = { from, to, start: performance.now(), duration: 750 }
    }
    invalidate()
  // Only a change to the view target should restart the camera flight.
  }, [networkHome, invalidate])

  useEffect(() => {
    networkStart.current = performance.now()
    invalidate()
  }, [props.network?.animationKey, invalidate])

  const previousCommand = useRef(props.command?.id)
  useEffect(() => {
    const command = props.command
    if (!command || command.id === previousCommand.current) return
    previousCommand.current = command.id
    const from = { rotation: view.current.rotation.clone(), zoom: view.current.zoom }
    const to = command.type === 'reset'
      ? { rotation: networkHome ?? measureHome ?? home, zoom: 1 }
      : { rotation: from.rotation, zoom: MathUtils.clamp(from.zoom * (command.type === 'in' ? 1.24 : 1 / 1.24), 0.72, 3.2) }
    motion.current.flight = { from, to, start: performance.now(), duration: 400 }
    invalidate()
  }, [props.command, home, measureHome, networkHome, invalidate])

  useEffect(() => {
    motion.current.comparisonStart = performance.now()
    invalidate()
  }, [props.comparison, invalidate])

  useEffect(() => {
    const region = input.current
    if (!region) return
    const pointers = new Map<number, { x: number; y: number }>()
    let dragged = false
    const horizontal = new Quaternion(), vertical = new Quaternion()
    function rotate(dx: number, dy: number) {
      motion.current.flight = null
      view.current.rotation.premultiply(horizontal.setFromAxisAngle(Y_AXIS, dx))
      view.current.rotation.premultiply(vertical.setFromAxisAngle(X_AXIS, dy))
      invalidate()
    }
    function zoom(factor: number) {
      motion.current.flight = null
      view.current.zoom = MathUtils.clamp(view.current.zoom * factor, 0.72, 3.2)
      invalidate()
    }
    function track(event: PointerEvent) {
      const rect = region!.getBoundingClientRect()
      const x = event.clientX - rect.left
      const y = event.clientY - rect.top
      cursor.current = x >= 0 && y >= 0 && x <= rect.width && y <= rect.height
        ? { x, y, touch: event.pointerType === 'touch' }
        : null
      invalidate()
    }
    function leave() {
      cursor.current = null
      invalidate()
    }
    function down(event: PointerEvent) {
      if (event.button !== 0 || (event.target as HTMLElement).closest('button')) return
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY })
      region!.setPointerCapture(event.pointerId)
      if (pointers.size === 1) dragged = false
      else dragged = true
      leave()
      if (dragged) region!.dataset.dragging = 'true'
    }
    function move(event: PointerEvent) {
      const previous = pointers.get(event.pointerId)
      if (!previous) {
        if (event.pointerType !== 'touch' && !(event.target as Element).closest('button')) track(event)
        else leave()
        return
      }
      const { clientX: x, clientY: y } = event
      if (!dragged && Math.hypot(x - previous.x, y - previous.y) < 5) return
      dragged = true
      region!.dataset.dragging = 'true'
      pointers.set(event.pointerId, { x, y })
      if (pointers.size > 1) {
        const other = [...pointers].find(([id]) => id !== event.pointerId)?.[1]
        if (!other) return
        const before = Math.hypot(previous.x - other.x, previous.y - other.y)
        const after = Math.hypot(x - other.x, y - other.y)
        if (before > 4 && after > 4) zoom(after / before)
        return
      }
      const sensitivity = 2.85 / Math.min(region!.clientWidth, region!.clientHeight) / view.current.zoom
      rotate((x - previous.x) * sensitivity, (y - previous.y) * sensitivity)
    }
    function up(event: PointerEvent) {
      const start = pointers.get(event.pointerId)
      if (!start) return
      pointers.delete(event.pointerId)
      if (pointers.size > 0) return
      delete region!.dataset.dragging
      if (event.type !== 'pointerup') {
        leave()
        return
      }
      if (!dragged && Math.hypot(event.clientX - start.x, event.clientY - start.y) < 5) {
        track(event)
        const { props, catalog, overlay } = selection.current
        const current = view.current
        const rect = region!.getBoundingClientRect()
        const nearest = props.discoveryEnabled && (!props.network || props.network.mode === 'discover')
          ? findNearby(catalog, overlay, cursor.current, current.rotation, current.zoom, rect.width, rect.height)[0]
          : undefined
        if (nearest && nearest.distance <= PICK_RADIUS) {
          leave()
          if (props.network) props.network.onPick(nearest.airport)
          else if (props.prediction !== null) props.onPredict(nearest.airport)
          else if (props.measurement !== null) props.onMeasure(nearest.airport)
          else props.onInspect(nearest.airport)
          return
        }
      }
      if (event.pointerType !== 'touch') track(event)
      else leave()
    }
    function wheel(event: WheelEvent) {
      const rect = region!.getBoundingClientRect()
      const radius = Math.min(rect.height, rect.width) * 0.49 * view.current.zoom
      if (Math.hypot(event.clientX - rect.left - rect.width / 2, event.clientY - rect.top - rect.height / 2) > radius) return
      event.preventDefault()
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? rect.height : 1
      zoom(Math.exp(-MathUtils.clamp(event.deltaY * unit, -130, 130) * 0.0025))
    }
    function key(event: KeyboardEvent) {
      if (event.target !== region) return
      const step = 0.14 / view.current.zoom
      switch (event.key) {
        case 'ArrowLeft': rotate(-step, 0); break
        case 'ArrowRight': rotate(step, 0); break
        case 'ArrowUp': rotate(0, -step); break
        case 'ArrowDown': rotate(0, step); break
        case '+': case '=': zoom(1.2); break
        case '-': zoom(1 / 1.2); break
        case 'Home':
          view.current = { rotation: (networkHome ?? measureHome ?? home).clone(), zoom: 1 }
          motion.current.flight = null
          invalidate()
          break
        default: return
      }
      event.preventDefault()
    }
    region.addEventListener('pointerdown', down)
    region.addEventListener('pointermove', move)
    region.addEventListener('pointerleave', leave)
    region.addEventListener('lostpointercapture', up)
    region.addEventListener('pointerup', up)
    region.addEventListener('pointercancel', up)
    region.addEventListener('wheel', wheel, { passive: false })
    region.addEventListener('keydown', key)
    return () => {
      region.removeEventListener('pointerdown', down)
      region.removeEventListener('pointermove', move)
      region.removeEventListener('pointerleave', leave)
      delete region.dataset.dragging
      cursor.current = null
      region.removeEventListener('lostpointercapture', up)
      region.removeEventListener('pointerup', up)
      region.removeEventListener('pointercancel', up)
      region.removeEventListener('wheel', wheel)
      region.removeEventListener('keydown', key)
    }
  }, [home, measureHome, networkHome, input, invalidate])

  useEffect(() => invalidate(), [overlay, graph, catalog, props.discoveryEnabled, invalidate])

  useFrame(({ camera, size }) => {
    if (size.width === 0 || size.height === 0) return
    const now = performance.now()
    const flight = motion.current.flight
    const current = view.current
    if (flight) {
      const step = reduced.current ? 1 : MathUtils.clamp((now - flight.start) / flight.duration, 0, 1)
      const ease = step * step * (3 - 2 * step)
      current.rotation.slerpQuaternions(flight.from.rotation, flight.to.rotation, ease)
      current.zoom = flight.from.zoom * (flight.to.zoom / flight.from.zoom) ** ease
      if (step < 1) invalidate()
      else motion.current.flight = null
    }
    if (group.current) group.current.quaternion.copy(current.rotation)
    const orthographic = camera as OrthographicCamera
    const divisor = Math.max(1, Math.min(size.width, size.height)) * 0.96 * current.zoom
    orthographic.left = -size.width / divisor
    orthographic.right = size.width / divisor
    orthographic.top = size.height / divisor
    orthographic.bottom = -size.height / divisor
    orthographic.updateProjectionMatrix()
    const time = (now - motion.current.comparisonStart) / 850
    const progress = networkMode || !props.comparison || reduced.current ? 1 : 1 - (1 - MathUtils.clamp(time, 0, 1)) ** 2
    if (graph) {
      const elapsed = reduced.current ? Infinity : now - networkStart.current
      if (paintNetwork(networkLayer.current, graph, current.rotation, current.zoom, size.width, size.height, elapsed)) invalidate()
    } else {
      paintOverlay(elements.current, overlay, current.rotation, current.zoom, size.width, size.height, progress)
    }
    if (overview) {
      paintOverview(discovery.current?.querySelector('path') ?? null, catalog, current.rotation, current.zoom, size.width, size.height)
    }
    const nearby = props.discoveryEnabled && (!networkMode || discovering)
      ? findNearby(catalog, overlay, cursor.current, current.rotation, current.zoom, size.width, size.height)
      : []
    const cue = discovering ? 'Click to select origin' : predicting
      ? props.prediction!.length ? 'Click to select destination' : 'Click to select origin'
      : measuring ? 'Click to select' : 'Click to inspect'
    paintDiscovery(discovery.current, nearby, size.width, size.height, cue)
    if (progress < 1) invalidate()
  })

  return (
    <>
      <group ref={group}><Earth /></group>
      <Atmosphere />
    </>
  )
}

function StaticGlobe({ origin, destination, measurement, prediction, network, onInspect }: GlobeProps) {
  const message = network ? 'The interactive globe is unavailable. Use the network controls to explore routes.' : prediction
    ? 'The interactive globe is unavailable. Use airport search to select the prediction route.'
    : measurement ? 'Use airport search below to measure a distance.' : 'The interactive globe is unavailable. Selected airports'
  return (
    <div className="atlas-static">
      <img src={`${import.meta.env.BASE_URL}earth/day.webp`} alt="" />
      <p>{message}</p>
      {!network && !measurement && !prediction && [origin, destination].map((airport) => (
        <button type="button" key={airport.id} onClick={() => onInspect(airport)}>
          {airport.code} · {airport.city} · {airport.lat.toFixed(2)}°, {airport.lon.toFixed(2)}°
        </button>
      ))}
    </div>
  )
}

class GlobeBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() { return this.state.failed ? this.props.fallback : this.props.children }
}

export default function Globe(props: GlobeProps) {
  const input = useRef<HTMLDivElement>(null)
  const discovery = useRef<HTMLDivElement>(null)
  const networkLayer = useRef<HTMLDivElement>(null)
  const graph = useMemo(() => buildNetwork(props.network), [props.network])
  const elements = useRef(new Map<string, HTMLElement | SVGElement>())
  const networkOpen = !!props.network
  const overlay = useMemo(() => networkOpen ? EMPTY_OVERLAY : buildOverlay(props), [networkOpen, props.origin, props.destination, props.partners, props.comparison, props.showShared, props.measurement, props.prediction])
  const [failed, setFailed] = useState(false)
  const onFail = useMemo(() => () => setFailed(true), [])
  const fallback = <StaticGlobe {...props} />
  const predictionOrigin = props.prediction?.[0]
  const predictionPrompt = predictionOrigin
    ? `Prediction origin ${predictionOrigin.code} selected. Select a destination on the globe or use airport search.`
    : 'Select a prediction origin on the globe or use airport search.'
  const networkPrompt = props.network?.mode === 'discover'
    ? props.network.origin
      ? `Discovering routes from ${props.network.origin.code}. Select another airport to change the origin.`
      : 'Select a discovery origin on the globe or use airport search.'
    : props.network ? 'Explore the local route network.' : ''
  const prompt = networkPrompt || (props.prediction ? predictionPrompt : '')
  return (
    <div
      className="atlas-globe"
      data-predicting={(props.network?.mode === 'discover' || (!props.network && props.prediction !== null)) || undefined}
      ref={input}
      tabIndex={0}
      role="region"
      aria-label={`Interactive Earth. ${prompt ? `${prompt} ` : ''}Use arrow keys to rotate, plus and minus to zoom, and Home to recenter.`}
    >
      <svg className="atlas-stars" aria-hidden="true">
        {stars.map((star, index) => (
          <circle key={index} cx={`${star.x}%`} cy={`${star.y}%`} r={star.size} fill="#ccdfff" opacity={star.opacity} />
        ))}
      </svg>
      <GlobeBoundary fallback={fallback}>
        {failed ? fallback : (
          <>
            <Canvas
              className="atlas-canvas"
              orthographic
              camera={{ position: [0, 0, 4], near: 0.1, far: 10 }}
              frameloop="demand"
              dpr={[1, 1.6]}
              gl={{ alpha: true, antialias: true, powerPreference: 'high-performance' }}
              fallback={fallback}
            >
              <GlobeScene props={props} overlay={overlay} elements={elements} input={input} discovery={discovery} networkLayer={networkLayer} graph={graph} onFail={onFail} />
            </Canvas>
            <Discovery layer={discovery} overview={props.network
              ? props.network.mode === 'discover' && !props.network.origin
              : !!props.prediction || (!!props.measurement && props.measurement.length < 2)} />
            {graph
              ? <NetworkOverlay graph={graph} layer={networkLayer} />
              : <RouteOverlay overlay={overlay} elements={elements} props={props} />}
          </>
        )}
      </GlobeBoundary>
    </div>
  )
}
