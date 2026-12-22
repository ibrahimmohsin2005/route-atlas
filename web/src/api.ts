import type {Airport, Catalog, Comparison, Metric, ModelId, ModelResult, Pair, Reveal, Ranking, Recovery, Evidence} from './types'

export const modelIds = ['seal', 'walkpool'] as const
export const modelNames: Record<ModelId, string> = {seal: 'SEAL', walkpool: 'WalkPool'}

const spaceId = import.meta.env.MODE === 'localdemo'
  ? new URL('/space', window.location.origin).href
  : import.meta.env.VITE_SPACE_ID?.trim()
const apiBase = import.meta.env.VITE_API_BASE?.replace(/\/$/, '') || '/api'
const transportTimeout = 45_000
const pendingNoticeDelay = 10_000

class ResponseError extends Error {
  constructor() {
    super('The service returned an inconsistent response. Please retry.')
  }
}

function check(value: unknown): asserts value {
  if (!value) throw new ResponseError()
}

function record(value: unknown): Record<string, unknown> {
  check(typeof value === 'object' && value !== null && !Array.isArray(value))
  return value as Record<string, unknown>
}

function list(value: unknown): unknown[] {
  check(Array.isArray(value))
  return value
}

function string(value: unknown): string {
  check(typeof value === 'string')
  return value
}

function number(value: unknown, min = 0, max = Infinity): number {
  check(typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max)
  return value
}

function integer(value: unknown): number {
  const result = number(value)
  check(Number.isSafeInteger(result))
  return result
}

function boolean(value: unknown): boolean {
  check(typeof value === 'boolean')
  return value
}

function airport(value: unknown): Airport {
  const entry = record(value)
  const code = string(entry.code)
  check(code.length > 0)
  return {
    icao: entry.icao ? string(entry.icao) : undefined, timezone: entry.timezone ? string(entry.timezone) : undefined,
    elevation_ft: entry.elevation_ft == null ? undefined : number(entry.elevation_ft, -2000),
    runways: entry.runways == null ? undefined : integer(entry.runways),
    longest_m: entry.longest_m == null ? undefined : integer(entry.longest_m),
    id: integer(entry.id), code, city: string(entry.city), name: string(entry.name),
    country: string(entry.country), lat: number(entry.lat, -90, 90), lon: number(entry.lon, -180, 180),
  }
}

export function pairKey([a, b]: Pair): string {
  return a < b ? `${a}/${b}` : `${b}/${a}`
}

function pair(value: unknown): Pair {
  const entries = list(value)
  check(entries.length === 2)
  const a = integer(entries[0])
  const b = integer(entries[1])
  check(a !== b)
  return [a, b]
}

function metric(value: unknown): Metric {
  const entry = record(value)
  const confusion = list(entry.confusion).map(row => list(row).map(integer))
  check(confusion.length === 2 && confusion.every(row => row.length === 2))
  return {
    roc_auc: number(entry.roc_auc, 0, 1), average_precision: number(entry.average_precision, 0, 1),
    f1: number(entry.f1, 0, 1), accuracy: number(entry.accuracy, 0, 1),
    precision: number(entry.precision, 0, 1), recall: number(entry.recall, 0, 1),
    median_ms: number(entry.median_ms), p95_ms: number(entry.p95_ms), size_bytes: integer(entry.size_bytes), confusion,
  }
}

function modelResult(value: unknown): ModelResult {
  const entry = record(value)
  const score = number(entry.score, 0, 1)
  const label = boolean(entry.label)
  check(label === (score >= .5))
  return {score, label, inference_ms: number(entry.inference_ms)}
}

function formatError(error: unknown): string {
  if (error instanceof ResponseError) return error.message
  if (error instanceof Error && error.name === 'TimeoutError') return 'The service took too long to respond. Please retry.'
  return 'Couldn’t reach the prediction service. Please retry.'
}

export {formatError}

let spaceClient: Promise<Awaited<ReturnType<typeof import('@gradio/client').Client.connect>>> | undefined

function connectSpace(id: string, signal: AbortSignal) {
  spaceClient ??= import('@gradio/client').then(({Client}) => Client.connect(id))
  const connection = spaceClient
  const forget = () => { if (spaceClient === connection) spaceClient = undefined }
  signal.addEventListener('abort', forget, {once: true})
  return connection.catch(error => {
    forget()
    throw error
  }).finally(() => signal.removeEventListener('abort', forget))
}

async function transport(operation: 'pairs' | 'compare' | 'reveal' | 'discover' | 'recover' | 'explain', signal: AbortSignal, ids?: Pair | [number]): Promise<unknown> {
  if (spaceId) {
    const client = await connectSpace(spaceId, signal)
    signal.throwIfAborted()
    const job = client.submit(`/${operation}`, ids ?? [])
    const cancel = () => { void job.cancel().catch(() => {}) }
    signal.addEventListener('abort', cancel, {once: true})
    try {
      for await (const event of job) {
        if (event.type === 'data') {
          check(Array.isArray(event.data) && event.data.length === 1)
          return event.data[0]
        }
        if (event.type === 'status' && event.stage === 'error') throw new Error('Prediction request failed')
      }
      signal.throwIfAborted()
      throw new ResponseError()
    } finally {
      signal.removeEventListener('abort', cancel)
    }
  }

  const headers = {Accept: 'application/json'}
  const response = await fetch(`${apiBase}/${operation}`, ids ? {
    signal, method: 'POST', headers: {...headers, 'Content-Type': 'application/json'},
    body: JSON.stringify({a: ids[0], b: ids[1]}),
  } : {signal, headers})
  if (!response.ok) throw new Error(`Prediction service responded with ${response.status}`)
  return response.json()
}

export function request<T>(
  controller: AbortController,
  call: (signal: AbortSignal) => Promise<T>,
  onSlow: () => void,
): Promise<T> {
  const {signal} = controller
  const slowTimer = window.setTimeout(() => { if (!signal.aborted) onSlow() }, pendingNoticeDelay)
  const timeout = window.setTimeout(() => {
    controller.abort(new DOMException('Request timed out', 'TimeoutError'))
  }, transportTimeout)
  let onAbort: () => void
  return new Promise<T>((resolve, reject) => {
    onAbort = () => reject(signal.reason)
    if (signal.aborted) reject(signal.reason)
    else {
      signal.addEventListener('abort', onAbort, {once: true})
      call(signal).then(resolve, reject)
    }
  }).finally(() => {
    window.clearTimeout(slowTimer)
    window.clearTimeout(timeout)
    signal.removeEventListener('abort', onAbort)
  })
}

export async function getCatalog(signal: AbortSignal): Promise<Catalog> {
  const entry = record(await transport('pairs', signal))
  const airports = list(entry.airports).map(airport)
  const pairs = list(entry.pairs).map(pair)
  const metrics = record(entry.metrics)
  const run_id = string(entry.run_id)
  const snapshot = string(entry.snapshot)
  const ids = new Set(airports.map(item => item.id))
  const pairKeys = new Set(pairs.map(pairKey))
  check(run_id.length > 0 && snapshot.length > 0)
  check(ids.size === airports.length && pairs.length > 0)
  check(pairKeys.size === pairs.length)
  check(pairs.every(([a, b]) => ids.has(a) && ids.has(b)))
  const latency_sample_count = entry.latency_sample_count === undefined ? undefined : integer(entry.latency_sample_count)
  const disagreement_pairs = entry.disagreement_pairs === undefined ? undefined : list(entry.disagreement_pairs).map(pair)
  if (disagreement_pairs) {
    const disagreementKeys = new Set(disagreement_pairs.map(pairKey))
    check(disagreementKeys.size === disagreement_pairs.length)
    check([...disagreementKeys].every(key => pairKeys.has(key)))
  }
  return {run_id, snapshot, airports, pairs, latency_sample_count, disagreement_pairs, metrics: {seal: metric(metrics.seal), walkpool: metric(metrics.walkpool)}}
}

function confirmIdentity(entry: Record<string, unknown>, selectedPair: Pair, run: string) {
  const responsePair = pair(entry.pair)
  check(entry.run_id === run && pairKey(responsePair) === pairKey(selectedPair))
  return responsePair
}

export async function getComparison(signal: AbortSignal, ids: Pair, runId: string): Promise<Comparison> {
  const entry = record(await transport('compare', signal, ids))
  const responsePair = confirmIdentity(entry, ids, runId)
  const models = record(entry.models)
  const shared = list(entry.shared).map(airport)
  const sharedCount = integer(entry.shared_count)
  check(shared.length <= Math.min(3, sharedCount))
  check(new Set(shared.map(item => item.id)).size === shared.length)
  check(shared.every(item => !ids.includes(item.id)))
  return {
    run_id: runId, pair: responsePair, shared, shared_count: sharedCount,
    models: {seal: modelResult(models.seal), walkpool: modelResult(models.walkpool)},
  }
}

export async function getReveal(signal: AbortSignal, ids: Pair, runId: string): Promise<Reveal> {
  const entry = record(await transport('reveal', signal, ids))
  const responsePair = confirmIdentity(entry, ids, runId)
  const listed = boolean(entry.listed)
  const carriers = list(entry.carriers).map(string)
  check(listed || carriers.length === 0)
  return {run_id: runId, pair: responsePair, listed, carriers}
}

export function formatScore(score: number): string {
  for (let digits = 2; digits <= 6; digits += 1) {
    const rounded = score.toFixed(digits)
    if ((Number(rounded) >= .5) === (score >= .5)) return rounded
  }
  return score.toString()
}

export function formatLatency(milliseconds: number): string {
  if (milliseconds > 0 && milliseconds < .001) return '<0.001 ms'
  return `${milliseconds.toFixed(milliseconds < 1 ? 3 : 1)} ms`
}

export async function discover(signal:AbortSignal, origin:number, catalog:Catalog):Promise<Ranking> {
  const result = record(await transport('discover',signal,[origin]))
  check(result.run_id === catalog.run_id && result.origin === origin)
  const candidates = integer(result.candidates)
  const ids = new Set(catalog.airports.map(a => a.id))
  check(candidates < ids.size)
  function rows(model:ModelId) {
    const ranking = list(record(result.models)[model]).map(item => {
      const row = record(item)
      const id = integer(row.id)
      check(ids.has(id) && id !== origin)
      return {id,score:number(row.score,0,1)}
    })
    check(ranking.length === Math.min(20,candidates) && new Set(ranking.map(r => r.id)).size === ranking.length)
    check(ranking.every((row,i) => i === 0 || ranking[i-1].score >= row.score))
    return ranking
  }
  return {origin,candidates,models:{seal:rows('seal'),walkpool:rows('walkpool')}}
}

export async function recover(signal:AbortSignal, ranking:Ranking, run:string):Promise<Recovery> {
  const result = record(await transport('recover',signal,[ranking.origin]))
  check(result.run_id === run && result.origin === ranking.origin)
  const hidden = integer(result.hidden)
  check(hidden <= ranking.candidates)
  function outcomes(model:ModelId) {
    const entry = record(record(result.models)[model])
    const listed = list(entry.listed).map(boolean)
    const first_rank = entry.first_rank === null ? null : integer(entry.first_rank)
    check(listed.length === ranking.models[model].length && listed.filter(Boolean).length <= hidden)
    check(first_rank === null ? hidden === 0 : hidden > 0 && first_rank > 0 && first_rank <= ranking.candidates)
    check(listed.includes(true) ? first_rank === listed.indexOf(true)+1 : first_rank === null || first_rank > listed.length)
    return {listed,first_rank}
  }
  return {hidden,models:{seal:outcomes('seal'),walkpool:outcomes('walkpool')}}
}

export async function explain(signal:AbortSignal, ids:Pair, catalog:Catalog):Promise<Evidence> {
  const result = record(await transport('explain',signal,ids))
  confirmIdentity(result,ids,catalog.run_id)
  const airports = new Set(catalog.airports.map(a => a.id))
  const nodes = list(result.nodes).map(integer)
  const shared = list(result.shared).map(integer)
  check(nodes.length <= 24 && nodes.every(id => airports.has(id)) && new Set(nodes).size === nodes.length)
  check(ids.every(id => nodes.includes(id)) && shared.every(id => nodes.includes(id) && !ids.includes(id)))
  const edges = list(result.edges).map(item => {
    const entry = record(item)
    const a = integer(entry.a), b = integer(entry.b)
    check(a !== b && nodes.includes(a) && nodes.includes(b) && pairKey([a,b]) !== pairKey(ids))
    const delta = record(entry.delta)
    return {a,b,delta:{seal:number(delta.seal,-1,1),walkpool:number(delta.walkpool,-1,1)}}
  })
  check(new Set(edges.map(({a,b}) => pairKey([a,b]))).size === edges.length)
  return {nodes,shared,edges}
}
