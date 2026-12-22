import type { RefObject } from 'react'
import { MathUtils, Quaternion, Vector3 } from 'three'
import { networkSegments, type Graph } from './networkGeometry'
import './network.css'

export function paintNetwork(
  layer: HTMLDivElement | null, graph: Graph, rotation: Quaternion, zoom: number,
  width: number, height: number, elapsed: number,
) {
  if (!layer) return false
  const radius = Math.min(width, height) * 0.48 * zoom
  const scratch = new Vector3()
  const pathLayer = layer.children[0]
  const dotLayer = layer.children[1]
  const labels = layer.children[2]
  if (pathLayer.children.length !== graph.edges.length || labels.children.length !== graph.nodes.length) return false
  function projection(point: Vector3) {
    scratch.copy(point).applyQuaternion(rotation)
    return {
      x: width / 2 + scratch.x * radius,
      y: height / 2 - scratch.y * radius,
      front: scratch.z > 0.025,
      visible: scratch.z >= 0 || scratch.x ** 2 + scratch.y ** 2 >= 1,
    }
  }
  let animating = false
  for (const [index, edge] of graph.edges.entries()) {
    const progress = MathUtils.clamp((elapsed - edge.delay) / 570, 0, 1)
    animating ||= progress < 1
    const head = (1 - (1 - progress) ** 2) * networkSegments
    let path = ''
    let penDown = false
    for (let step = 0; step <= Math.ceil(head) && progress > 0; step++) {
      const location = step > head
        ? edge.points[step - 1].clone().lerp(edge.points[step], head % 1)
        : edge.points[step]
      const pixel = projection(location)
      if (pixel.visible) path += `${penDown ? 'L' : 'M'}${pixel.x.toFixed(1)} ${pixel.y.toFixed(1)}`
      penDown = pixel.visible
    }
    const element = pathLayer.children[index]
    if (element.getAttribute('d') !== path) element.setAttribute('d', path)
  }

  const occupied: { x: number; y: number; width: number }[] = []
  const maxLabels = width < 480 ? 5 : graph.discover ? 10 : 8
  for (const [index, node] of graph.nodes.entries()) {
    const { x, y, front } = projection(node.point)
    const visible = front && x >= 5 && x <= width - 5 && y >= 5 && y <= height - 5
    const dot = dotLayer.children[index] as HTMLElement
    const label = labels.children[index] as HTMLElement
    dot.hidden = !visible
    if (!visible) {
      label.hidden = true
      continue
    }
    dot.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`
    const labelWidth = Math.max(31, 12 + node.airport.code.length * 7)
    const candidates = [
      { x: x + 8, y: y - 8 }, { x: x - labelWidth - 8, y: y - 8 },
      { x: x - labelWidth / 2, y: y + 8 }, { x: x - labelWidth / 2, y: y - 24 },
    ]
    const position = node.priority > 0 && occupied.length < maxLabels && candidates.find((candidate) =>
      candidate.x >= 6 && candidate.x + labelWidth <= width - 6 &&
      candidate.y >= 6 && candidate.y + 16 <= height - 6 &&
      !occupied.some((box) => candidate.x < box.x + box.width + 4 && candidate.x + labelWidth + 4 > box.x &&
        candidate.y < box.y + 19 && candidate.y + 19 > box.y),
    )
    label.hidden = !position
    if (!position) continue
    occupied.push({ ...position, width: labelWidth })
    label.style.transform = `translate3d(${position.x.toFixed(1)}px, ${position.y.toFixed(1)}px, 0)`
  }
  return animating
}

export function NetworkOverlay({ graph, layer }: { graph: Graph; layer: RefObject<HTMLDivElement | null> }) {
  return (
    <div className="atlas-network-layer" ref={layer} data-focused={graph.focused || undefined} aria-hidden="true">
      <svg className="atlas-paths">
        {graph.edges.map(({ key, tone, active }) => (
          <path key={key} className="atlas-network-edge" data-tone={tone} data-active={active || undefined} />
        ))}
      </svg>
      <div>
        {graph.nodes.map(({ airport, tone }) => (
          <span key={airport.id} className="atlas-network-point" data-tone={tone} hidden />
        ))}
      </div>
      <div>
        {graph.nodes.map(({ airport, tone }) => (
          <span key={airport.id} className="atlas-network-label" data-tone={tone} hidden>{airport.code}</span>
        ))}
      </div>
    </div>
  )
}
