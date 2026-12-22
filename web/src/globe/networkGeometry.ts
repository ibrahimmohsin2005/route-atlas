import type { Vector3 } from 'three'
import type { Airport, GlobeProps } from '../types'
import { airportVector, greatCircle } from './geography'

type Network = NonNullable<GlobeProps['network']>
type Tone = 'origin' | 'active' | 'ranked' | 'listed' | 'absent' | 'shared' | 'context'
type Node = { airport: Airport; point: Vector3; tone: Tone; priority: number }
export const networkSegments = 80

export function buildNetwork(network: Network | undefined) {
  if (!network) return null
  const nodes = new Map<number, Node>()
  function put(airport: Airport, tone: Tone, priority: number) {
    if ((nodes.get(airport.id)?.priority ?? -1) >= priority) return
    nodes.set(airport.id, { airport, point: airportVector(airport), tone, priority })
  }
  if (network.origin) put(network.origin, 'origin', 1100)
  const discover = network.mode === 'discover'
  if (!discover) {
    if (network.destination) put(network.destination, 'active', 1050)
    for (const airport of network.shared ?? []) put(airport, 'shared', 975)
  }
  const connected = new Map<number, number>()
  const seen = new Set<string>()
  const edges = network.routes.flatMap((route, index) => {
    const { from, to, listed, rank, active } = route
    const key = from.id < to.id ? `${from.id}-${to.id}` : `${to.id}-${from.id}`
    if (from.id === to.id || seen.has(key)) return []
    seen.add(key)
    const tone: Tone = !discover && !active ? 'context'
      : listed === true ? 'listed' : listed === false ? 'absent'
      : active ? 'active' : rank === undefined ? 'context' : 'ranked'
    const priority = active ? 1000 : rank !== undefined && discover ? Math.max(40, 950 - rank) : 0
    put(from, tone, discover ? 0 : priority)
    put(to, tone, priority)
    for (const airport of [from, to]) connected.set(airport.id, (connected.get(airport.id) ?? 0) + 1)
    const circle = greatCircle(airportVector(from), airportVector(to))
    const lift = Math.min(0.15, circle.distance * (active ? 0.16 : discover ? 0.115 : 0.066))
    const points = Array.from({ length: networkSegments + 1 }, (_, step) => circle.point(step / networkSegments, lift))
    return [{
      key, points, tone, active: !!active,
      delay: discover ? Math.min(11, Math.max(0, (rank ?? index + 1) - 1)) * 40 : active ? 0 : Math.min(8, index) * 28,
    }]
  })
  if (!discover) {
    for (const node of nodes.values()) {
      if (!node.priority) node.priority = Math.min(24, connected.get(node.airport.id) ?? 0) * 2
    }
  }
  return {
    nodes: [...nodes.values()].sort((a, b) => b.priority - a.priority),
    focused: edges.some((edge) => edge.active),
    edges: edges.sort((a, b) => Number(a.active) - Number(b.active) || Number(b.tone === 'context') - Number(a.tone === 'context')),
    discover,
  }
}

export type Graph = NonNullable<ReturnType<typeof buildNetwork>>
