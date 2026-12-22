import assert from 'node:assert/strict'
import { test } from 'node:test'
import { airportVector } from '../src/globe/geography.ts'
import { registerHooks } from 'node:module'

const hook = registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier === './geography') return nextResolve('./geography.ts', context)
    return nextResolve(specifier, context)
  },
})
const { buildNetwork } = await import('../src/globe/networkGeometry.ts')
hook.deregister()

const origin = { id: 1, code: 'SEA', lat: 47.449, lon: -122.309 }
const destination = { id: 2, code: 'HND', lat: 35.5494, lon: 139.7798 }
const shared = { id: 3, code: 'YVR', lat: 49.1947, lon: -123.1792 }
function graph(mode, routes) {
  return buildNetwork({ mode, origin, routes })
}

test('ranked arcs begin at the origin, stagger by rank and remain above the sphere', () => {
  const { nodes, edges } = graph('discover', [
    { from: origin, to: destination, rank: 1 },
    { from: origin, to: shared, rank: 2, listed: false },
  ])
  assert.deepEqual(nodes.map((node) => node.tone), ['origin', 'ranked', 'absent'])
  for (const [index, edge] of edges.entries()) {
    assert.deepEqual(edge.points.at(0), airportVector(origin))
    assert.deepEqual(edge.points.at(-1), airportVector([destination, shared][index]))
    assert(edge.points.slice(1, -1).every((point) => point.length() > 1))
  }
  assert(edges[1].delay > edges[0].delay)
})

test('the explanatory route renders over its undirected context edges', () => {
  const { nodes, edges } = graph('explain', [
    { from: origin, to: destination, active: true },
    { from: origin, to: shared },
    { from: shared, to: origin },
    { from: shared, to: destination },
    { from: destination, to: destination },
  ])
  assert.deepEqual(edges.map((edge) => edge.tone), ['context', 'context', 'active'])
  assert.deepEqual(nodes.map((node) => node.airport.code), ['SEA', 'HND', 'YVR'])
})

test('an isolated destination and shared connections take label priority', () => {
  const other = { id: 4, code: 'JFK', lat: 40.6413, lon: -73.7781 }
  const { nodes } = buildNetwork({
    mode: 'explain', origin, destination, shared: [shared],
    routes: [{ from: origin, to: other }],
  })
  assert.deepEqual(nodes.map((node) => node.tone), ['origin', 'active', 'shared', 'context'])
})
