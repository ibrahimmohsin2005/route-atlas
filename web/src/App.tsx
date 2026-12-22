import {
  ArrowLeftRight, ArrowUpRight, ChevronDown, Crosshair, LoaderCircle, Maximize, Menu, Minimize,
  Radar, ScanSearch, Minus, Network, Plus, Shuffle, X, Ruler, ChartNoAxesColumn, BookOpen, Eye, History, MousePointer2, Route,
} from 'lucide-react'
import {useEffect, useMemo, useRef, useState} from 'react'
import {useNetwork, type NetworkTool} from './NetworkPanel'
import PairDock from './PairDock'
import AirportDetail from './AirportDetail'
import AirportPicker from './AirportPicker'
import type {AirportField} from './AirportPicker'
import Globe from './globe/Globe'
import LabDialog from './LabDialog'
import type {BenchmarkSelection, DialogMode} from './LabDialog'
import {formatError, formatLatency, formatScore, getCatalog, getComparison, getReveal, modelIds, modelNames, pairKey, request} from './api'
import type {Airport, Catalog, Comparison, GlobeProps, ModelId, ModelResult, Pair, Reveal} from './types'

type RequestState<T> =
  | {status: 'idle'}
  | {status: 'pending'; slow: boolean}
  | {status: 'success'; data: T}
  | {status: 'error'; message: string}

const noPartners: Airport[] = []
const westernAirports = ['JFK', 'EWR', 'BOS', 'PHL', 'IAD', 'BWI', 'YYZ', 'YUL']
const easternAirports = ['LHR', 'LGW', 'DUB', 'CDG', 'AMS', 'MAN', 'BRU', 'SNN']

function startPair(catalog: Catalog) {
  const airports = new Map(catalog.airports.map(airport => [airport.id, airport]))
  let selected = catalog.pairs[0]
  let best = Infinity
  for (const ids of catalog.pairs) {
    let [a, b] = ids.map(id => airports.get(id)!)
    if (a.lon > b.lon) [a, b] = [b, a]
    if (a.code === 'ORD' && b.code === 'LHR') return [a.id, b.id] as Pair
    if (a.lat < 20 || a.lat > 65 || a.lon < -100 || a.lon > -50) continue
    if (b.lat < 30 || b.lat > 65 || b.lon < -15 || b.lon > 20) continue
    const west = westernAirports.indexOf(a.code)
    const east = easternAirports.indexOf(b.code)
    const rank = (west < 0 ? westernAirports.length : west) + (east < 0 ? easternAirports.length : east)
    if (rank >= best) continue
    selected = [a.id, b.id]
    best = rank
  }
  return selected
}

function indexCatalog(catalog: Catalog) {
  const airports = new Map(catalog.airports.map(airport => [airport.id, airport]))
  const benchmark = new Set(catalog.pairs.map(pairKey))
  const partners = new Map<number,Airport[]>()
  for (const [a,b] of catalog.pairs) {
    for (const [id,other] of [[a,b],[b,a]]) {
      if (!partners.has(id)) partners.set(id,[])
      partners.get(id)!.push(airports.get(other)!)
    }
  }
  const all = [...catalog.airports].sort((a,b) => a.code.localeCompare(b.code))
  return {airports, benchmark, partners, all}
}

function ModelColumn({id, model, record, open, onToggle}: {
  id: ModelId; model: ModelResult | undefined; record: Reveal | null; open: boolean; onToggle: () => void
}) {
  const verdict = model ? model.label ? 'Listed' : 'Unlisted' : '—'
  const correctness = record && model ? model.label === record.listed ? 'Correct' : 'Incorrect' : null
  const latency = model ? formatLatency(model.inference_ms) : ''
  const info = model ? `Score ${formatScore(model.score)} · ${latency} CPU` : ''
  return (
    <div className={`model-column model-${id}`}>
      <button className="model-button" type="button" onClick={onToggle} disabled={!model}
        aria-label={`${modelNames[id]} ${verdict}${correctness ? `, ${correctness}` : ''}${info ? `, ${info}` : ''}`}
        aria-expanded={model ? open : undefined}>
        <span className="model-label"><span className="model-line" aria-hidden />{modelNames[id]}</span>
        <span className="model-verdict">{verdict}{correctness && <small className="model-correctness"> · {correctness}</small>}</span>
        <strong className="model-score">{model ? formatScore(model.score) : '—'}</strong>
      </button>
      {model && <div className={`model-tooltip glass${open ? ' is-open' : ''}`} aria-hidden={!open}>
        <strong>{formatScore(model.score)}</strong><span>{latency} CPU</span>
      </div>}
    </div>
  )
}

export default function App() {
  const [catalogState, setCatalogState] = useState<RequestState<Catalog>>({status: 'pending', slow: false})
  const [comparisonState, setComparisonState] = useState<RequestState<Comparison>>({status: 'idle'})
  const [revealState, setRevealState] = useState<RequestState<Reveal>>({status: 'idle'})
  const [selection, setSelection] = useState<{pair: Pair; fromDisagreement: boolean} | null>(null)
  const [picker, setPicker] = useState<AirportField | null>(null)
  const [tool, setTool] = useState<{mode:'predict'|'measure'; points:Airport[]} | null>(null)
  const [networkTool,setNetworkTool] = useState<NetworkTool|null>(null)
  const discoverButton = useRef<HTMLButtonElement>(null)
  const explainButton = useRef<HTMLButtonElement>(null)
  const measurement = tool?.mode === 'measure' ? tool.points : null
  const prediction = tool?.mode === 'predict' ? tool.points : null
  const [predictionCommit, setPredictionCommit] = useState(0)
  const predictButton = useRef<HTMLButtonElement>(null)
  const [distanceUnit, setDistanceUnit] = useState<GlobeProps['distanceUnit']>('km')
  const measureButton = useRef<HTMLButtonElement>(null)
  const [menu, setMenu] = useState(false)
  const [dialog, setDialog] = useState<DialogMode | null>(null)
  const [showShared, setShowShared] = useState(false)
  const [activeModel, setActiveModel] = useState<ModelId | null>(null)
  const [inspected, setInspected] = useState<Airport | null>(null)
  const [fullscreen, setFullscreen] = useState(false)
  const [command, setCommand] = useState<GlobeProps['command']>(null)
  const routeTrigger = useRef<HTMLButtonElement>(null)
  const menuTrigger = useRef<HTMLButtonElement>(null)
  const dialogTrigger = useRef<HTMLElement | null>(null)
  const catalogRequest = useRef<AbortController | null>(null)
  const pairRequest = useRef<AbortController | null>(null)
  const selectionId = useRef(0)
  const catalog = catalogState.status === 'success' ? catalogState.data : null
  const comparison = comparisonState.status === 'success' ? comparisonState.data : null
  const record = revealState.status === 'success' ? revealState.data : null
  const index = useMemo(() => catalog && indexCatalog(catalog), [catalog])
  const selected = selection?.pair ?? null
  const origin = selected && index?.airports.get(selected[0])
  const destination = selected && index?.airports.get(selected[1])
  const heldOut = selected && index?.benchmark.has(pairKey(selected))
  const destinations = useMemo(() => index?.all.filter(a => a.id !== origin?.id) ?? [], [origin,index])

  function openNetwork(next:NetworkTool|null) {
    setPicker(null)
    setMenu(false)
    setActiveModel(null)
    setInspected(null)
    setTool(null)
    setNetworkTool(next)
    if (!next) {
      const trigger = networkTool?.mode === 'discover' ? discoverButton : explainButton
      requestAnimationFrame(()=>trigger.current?.focus({preventScroll:true}))
    }
  }
  const chooseDiscovery = (airport:Airport|null) => openNetwork({mode:'discover',origin:airport})
  const {network,panel} = useNetwork(networkTool,catalog,index,chooseDiscovery,predictPair,()=>openNetwork(null))

  function openTool(mode: 'predict'|'measure'|null, points: Airport[] = []) {
    setPicker(null)
    setMenu(false)
    setActiveModel(null)
    setInspected(null)
    setNetworkTool(null)
    setTool(mode ? {mode,points} : null)
    if (!mode) (prediction ? predictButton : measureButton).current?.focus({preventScroll:true})
  }

  function predictPair(first: Airport, second: Airport) {
    if (!catalog || first.id === second.id) return
    const ids: Pair = [first.id,second.id]
    setPicker(null)
    selectPair(ids)
    setPredictionCommit(n => n + 1)
    void compare(ids, catalog.run_id)
  }

  function setPoints(points: Airport[]) {
    if (!tool) return
    if (prediction && points.length === 2) predictPair(points[0],points[1])
    else setTool({...tool,points})
  }

  function pickAirport(airport: Airport) {
    if (!tool) return
    const [a,b] = tool.points
    if (picker === 'origin') {
      if (airport.id === b?.id) return
      setPoints(b ? [airport,b] : [airport])
    } else if (a && (!b || picker === 'destination')) {
      if (airport.id === a.id) return
      setPoints([a,airport])
    } else setPoints([airport])
    setPicker(null)
  }

  function selectPair(ids: Pair, fromDisagreement = false) {
    selectionId.current += 1
    pairRequest.current?.abort()
    pairRequest.current = null
    setComparisonState({status: 'idle'})
    setRevealState({status: 'idle'})
    setTool(null)
    setNetworkTool(null)
    setSelection({pair: ids, fromDisagreement})
    setShowShared(false)
    setActiveModel(null)
    setInspected(null)
  }

  async function compare(ids: Pair, runId: string) {
    if (pairRequest.current) return
    const revision = selectionId.current
    const controller = new AbortController()
    pairRequest.current = controller
    const current = () => selectionId.current === revision && pairRequest.current === controller
    setComparisonState({status: 'pending', slow: false})
    try {
      const data = await request(controller, signal => getComparison(signal, ids, runId), () => {
        if (current()) setComparisonState({status: 'pending', slow: true})
      })
      if (current()) setComparisonState({status: 'success', data})
    } catch (error) {
      if (current()) setComparisonState({status: 'error', message: formatError(error)})
    } finally {
      if (current()) pairRequest.current = null
    }
  }

  async function reveal(ids: Pair, runId: string) {
    if (!comparison || pairRequest.current) return
    const revision = selectionId.current
    const controller = new AbortController()
    pairRequest.current = controller
    const current = () => selectionId.current === revision && pairRequest.current === controller
    setRevealState({status: 'pending', slow: false})
    try {
      const data = await request(controller, signal => getReveal(signal, ids, runId), () => {
        if (current()) setRevealState({status: 'pending', slow: true})
      })
      if (current()) setRevealState({status: 'success', data})
    } catch (error) {
      if (current()) setRevealState({status: 'error', message: formatError(error)})
    } finally {
      if (current()) pairRequest.current = null
    }
  }

  async function loadCatalog() {
    catalogRequest.current?.abort()
    const controller = new AbortController()
    catalogRequest.current = controller
    const current = () => catalogRequest.current === controller
    setCatalogState({status: 'pending', slow: false})
    try {
      const data = await request(controller, getCatalog, () => {
        if (current()) setCatalogState({status: 'pending', slow: true})
      })
      if (!current()) return
      const ids = startPair(data)
      setCatalogState({status: 'success', data})
      selectPair(ids)
      void compare(ids, data.run_id)
    } catch (error) {
      if (current()) setCatalogState({status: 'error', message: formatError(error)})
    } finally {
      if (current()) catalogRequest.current = null
    }
  }

  useEffect(() => {
    void loadCatalog()
    const onFullscreenChange = () => setFullscreen(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', onFullscreenChange)
    return () => {
      const catalogAbort = catalogRequest.current
      const pairAbort = pairRequest.current
      catalogRequest.current = null
      pairRequest.current = null
      catalogAbort?.abort()
      pairAbort?.abort()
      document.removeEventListener('fullscreenchange', onFullscreenChange)
    }
  }, [])

  function closePicker() {
    setPicker(null)
    if (prediction) predictButton.current?.focus()
    else if (measurement) measureButton.current?.focus()
    else routeTrigger.current?.focus()
  }

  useEffect(() => {
    function onEscape(event: KeyboardEvent) {
      if (event.key !== 'Escape' || dialog) return
      if (inspected) setInspected(null)
      else if (picker) closePicker()
      else if (menu) {
        setMenu(false)
        menuTrigger.current?.focus()
      }
      else if (networkTool) openNetwork(null)
      else if (tool) openTool(null)
      else setActiveModel(null)
    }
    window.addEventListener('keydown', onEscape)
    return () => window.removeEventListener('keydown', onEscape)
  }, [dialog, inspected, picker, menu, tool, networkTool])

  useEffect(() => {
    if (!picker && !menu) return
    function dismiss(event: PointerEvent) {
      if (!(event.target instanceof Element)) return
      if (picker && !event.target.closest('.airport-picker, .route-trigger, .measure-field, .atlas-stage')) setPicker(null)
      if (menu && !event.target.closest('.atlas-menu, .menu-trigger')) setMenu(false)
    }
    window.addEventListener('pointerdown', dismiss)
    return () => window.removeEventListener('pointerdown', dismiss)
  }, [picker, menu])

  function changeAirport(airport: Airport, field: AirportField) {
    if (!selected || !index) return
    if (field === 'origin') {
      if (airport.id !== selected[0]) selectPair([airport.id, airport.id === selected[1] ? selected[0] : selected[1]])
      setPicker('destination')
    } else {
      if (airport.id === selected[0]) return
      if (airport.id !== selected[1]) selectPair([selected[0], airport.id])
      closePicker()
    }
  }

  function shufflePair(source?: BenchmarkSelection) {
    if (!catalog || !selected) return
    const options = source === 'disagreement' ? catalog.disagreement_pairs : catalog.pairs
    if (!options?.length) return
    const currentKey = pairKey(selected)
    const exclude = options.length > 1 ? options.findIndex(ids => pairKey(ids) === currentKey) : -1
    const draw = Math.floor(Math.random() * (options.length - (exclude >= 0 ? 1 : 0)))
    const ids = options[exclude >= 0 && draw >= exclude ? draw + 1 : draw]
    setPicker(null)
    selectPair(ids, source === 'disagreement')
    if (source) void compare(ids, catalog.run_id)
  }

  function openDialog(mode: DialogMode, trigger: HTMLElement | null) {
    dialogTrigger.current = trigger
    setPicker(null)
    setMenu(false)
    setDialog(mode)
  }

  function closeDialog(focus = dialogTrigger.current) {
    setDialog(null)
    requestAnimationFrame(() => focus?.focus())
  }

  function issueCommand(type: NonNullable<GlobeProps['command']>['type']) {
    setCommand(previous => ({type, id: (previous?.id ?? 0) + 1}))
  }

  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
    } catch {
      setFullscreen(Boolean(document.fullscreenElement))
    }
  }

  const comparisonBusy = comparisonState.status === 'pending'
  const revealBusy = revealState.status === 'pending'
  const compareError = comparisonState.status === 'error'
  const revealError = revealState.status === 'error'
  const actionLabel = comparisonBusy ? 'Comparing…' : revealBusy ? 'Revealing…' :
    compareError ? 'Retry comparison' : revealError ? 'Retry reveal' : comparison ? 'Reveal record' : 'Compare models'
  const errorText = compareError ? comparisonState.message : revealError ? revealState.message : ''
  const waitingForSpace = (comparisonBusy && comparisonState.slow) || (revealBusy && revealState.slow)
  const sharedNotice = showShared && comparison && (comparison.shared_count
    ? `${comparison.shared_count.toLocaleString()} shared airports in the reference graph${comparison.shared.length < comparison.shared_count ? ` · Showing ${comparison.shared.length}` : ''}`
    : 'No airports are shared in the reference graph.')
  const statusNotice = errorText || (waitingForSpace ? 'The prediction service may be starting up.' : sharedNotice)
  const dataStatus = catalog ? 'Historical data' : catalogState.status === 'error' ? 'Connection unavailable' : 'Connecting'

  return (
    <main className="atlas" data-network={network?.mode} data-measuring={measurement !== null || undefined} data-predicting={!!prediction || undefined}>
      <header className="atlas-header">
        <h1 className="brand"><span className="brand-mark" aria-hidden><i /><i /><i /></span>Route Atlas</h1>
        <span className="data-status" title={catalog?.snapshot}><History size={13} />{dataStatus}</span>
        <div className="header-tools">
          <button ref={predictButton} className="action-button predict-toggle" disabled={!catalog}
            aria-pressed={!!prediction} title={prediction ? 'Cancel prediction' : 'Pick two airports to run SEAL and WalkPool'}
            onClick={() => prediction ? openTool(null) : openTool('predict')}>
            {prediction ? <X size={18}/> : <Route size={18}/>}{prediction ? 'Cancel' : 'Predict'}
          </button>
          <button className="nav-text discover-toggle" ref={discoverButton} disabled={!catalog} aria-label="Discover routes"
            title="Discover missing routes from one airport" aria-pressed={network?.mode==='discover'}
            onClick={()=>network?.mode==='discover' ? openNetwork(null) : chooseDiscovery(null)}>
            <Radar size={18}/><span>Discover</span>
          </button>
          <button ref={measureButton} className="measure-toggle" disabled={!catalog} aria-label="Measure distance"
            title="Measure distance" aria-pressed={!!measurement} onClick={() => openTool(measurement ? null : 'measure')}>
            <Ruler size={18} /><span>{measurement ? 'Done' : 'Measure'}</span>
          </button>
          <nav className="top-nav" aria-label="About Route Atlas">
            <button className="nav-text" onClick={event => openDialog('benchmarks', event.currentTarget)}><ChartNoAxesColumn size={17} />Benchmarks</button>
            <button className="nav-text" onClick={event => openDialog('method', event.currentTarget)}><BookOpen size={16} />Method</button>
            {document.fullscreenEnabled && <button className="icon-button fullscreen" onClick={toggleFullscreen}
              aria-label={fullscreen ? 'Exit fullscreen' : 'Enter fullscreen'} title={fullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}>
              {fullscreen ? <Minimize /> : <Maximize />}
            </button>}
          </nav>
          <div className="mobile-top">
            <button ref={menuTrigger} className="icon-button menu-trigger" aria-label={menu ? 'Close menu' : 'Open menu'}
              aria-expanded={menu} aria-controls="atlas-menu" onClick={() => { setPicker(null); setMenu(value => !value) }}>
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>

      <div className="atlas-stage" aria-label="Interactive Earth">
        {origin && destination && index ? (
          <Globe network={network} origin={origin} destination={destination} comparison={comparison} command={command}
            airports={index.all} discoveryEnabled={!dialog && !menu && !inspected && (!picker || !!tool)}
            measurement={measurement} distanceUnit={distanceUnit} onMeasure={pickAirport}
            prediction={prediction} onPredict={pickAirport} predictionCommit={predictionCommit}
            showShared={!tool && showShared}
            partners={!tool && picker === 'destination' ? index.partners.get(origin.id) ?? noPartners : noPartners}
            onSelectPartner={airport => changeAirport(airport, 'destination')}
            onInspect={airport => { setPicker(null); setInspected(airport) }} inspect={inspected} />
        ) : <div className="star-placeholder" aria-hidden />}
      </div>

      {origin && destination && (
        <>
          <div className="scene-tools" role="group" aria-label="Globe controls">
            <button className="icon-button" onClick={() => issueCommand('in')} aria-label="Zoom in" title="Zoom in"><Plus /></button>
            <button className="icon-button" onClick={() => issueCommand('out')} aria-label="Zoom out" title="Zoom out"><Minus /></button>
            <button className="icon-button" onClick={() => issueCommand('reset')} aria-label="Recenter globe" title="Recenter globe"><Crosshair /></button>
            {!tool && !network && comparison && <button className="icon-button shared-tool" onClick={() => setShowShared(value => !value)}
              aria-pressed={showShared} aria-label="Shared airports" title="Shared airports"><Network size={20} /></button>}
          </div>
          {!tool && !network && !picker && !statusNotice && !selection?.fromDisagreement &&
            <p className="gesture-hint"><MousePointer2 size={14} /><span className="with-mouse">Hover to find airports</span><span className="with-touch">Tap to explore airports</span></p>}
        </>
      )}

      {menu && (
        <div className="atlas-menu glass" id="atlas-menu">
          <button className="nav-text" onClick={() => openDialog('benchmarks', menuTrigger.current)}>Benchmarks <ArrowUpRight size={17} /></button>
          <button className="nav-text" onClick={() => openDialog('method', menuTrigger.current)}>Method <ArrowUpRight size={17} /></button>
          {!tool && !network && comparison && <button className="nav-text" onClick={() => { setShowShared(value => !value); setMenu(false) }} aria-pressed={showShared}>
            Shared airports <Network size={17} />
          </button>}
          {origin && <button className="nav-text" onClick={() => { issueCommand('reset'); setMenu(false) }}>Recenter globe <Crosshair size={17} /></button>}
        </div>
      )}

      {!catalog && (
        <section className="connection-state glass" aria-live="polite">
          {catalogState.status === 'error' ? (
            <><h2>Prediction service unavailable</h2><p>{catalogState.message}</p>
              <button className="action-button" onClick={() => { void loadCatalog() }}>Retry</button></>
          ) : (
            <><LoaderCircle className="spinner" size={23} aria-hidden /><h2>Connecting to the route dataset</h2>
              {catalogState.status === 'pending' && catalogState.slow && <p>The prediction service may be starting up.</p>}</>
          )}
        </section>
      )}

      {tool && index && (
        <PairDock mode={tool.mode} points={tool.points} airports={index.all} unit={distanceUnit} setUnit={setDistanceUnit}
          field={picker} setField={setPicker} onChange={setPoints} onExit={() => openTool(null)}
          onPredict={predictPair} />
      )}

      {panel}

      {!tool && !network && catalog && selected && origin && destination && (
        <section className="dock-wrap comparison-wrap" aria-label="Route comparison">
          <span className="sample-kind" title={heldOut ? 'This pair is part of the original benchmark.' : 'This pair may have appeared in training. It does not count towards benchmark results.'}>
            {heldOut ? 'Held-out test' : 'Exploratory'} <span>· Historical routes</span>
          </span>
          {picker && index && <AirportPicker origin={origin} destination={destination} field={picker} setField={setPicker}
            options={picker === 'origin' ? index.all : destinations}
            onSelect={airport => changeAirport(airport, picker)} onClose={closePicker} />}
          {!picker && (statusNotice || selection?.fromDisagreement) && (
            <div className="dock-notices" role="status">
              {statusNotice && <p className="dock-notice glass">{statusNotice}</p>}
              {selection?.fromDisagreement && <p className="dock-notice benchmark-selection glass">Selected from benchmark disagreements</p>}
            </div>
          )}
          <div className={`dock glass${record ? ' has-record' : ''}`}>
            <button ref={routeTrigger} className="route-trigger" type="button" aria-haspopup="dialog" aria-expanded={Boolean(picker)}
              aria-label={`Change airports, ${origin.code} ${origin.city}, ${destination.code} ${destination.city}`}
              onClick={() => { setActiveModel(null); setMenu(false); setPicker(value => value ? null : 'origin') }}>
              <span><strong>{origin.code}</strong><small>{origin.city}</small></span>
              <ArrowLeftRight size={16} aria-hidden />
              <span><strong>{destination.code}</strong><small>{destination.city}</small></span>
              <ChevronDown className="route-caret" size={18} aria-hidden />
            </button>
            <div className="dock-models" aria-live="polite">
              {modelIds.map(id => <ModelColumn key={id} id={id} model={comparison?.models[id]} record={record}
                open={activeModel === id} onToggle={() => setActiveModel(previous => previous === id ? null : id)} />)}
            </div>
            <div className="dock-action">
              {comparison && <button ref={explainButton} className="nav-text explain-toggle" aria-label="Explain prediction"
                title="Explain prediction" onClick={()=>openNetwork({mode:'explain',origin,destination,comparison})}>
                <ScanSearch size={18}/><span>Explain</span>
              </button>}
              {record ? (
                <div className={`record-result${record.listed ? ' is-listed' : ''}`} role="status">
                  <strong>{record.listed ? 'Nonstop listing found' : 'No nonstop listing in this snapshot'}</strong>
                  {record.carriers.length > 0 && <small>{record.carriers.join(', ')}</small>}
                </div>
              ) : (
                <button className={comparison ? 'action-button reveal-button' : 'action-button'} disabled={comparisonBusy || revealBusy} onClick={() => {
                  setPicker(null)
                  setActiveModel(null)
                  if (comparison) void reveal(selected, catalog.run_id)
                  else void compare(selected, catalog.run_id)
                }}>
                  {comparisonBusy || revealBusy ? <LoaderCircle size={18} className="spinner" /> : comparison ? <Eye size={18} /> : <Route size={18} />}
                  {actionLabel}
                </button>
              )}
            </div>
            <button className="icon-button shuffle-button" type="button" onClick={() => shufflePair()}
              disabled={catalog.pairs.length < 2} aria-label="Shuffle pair" title="Shuffle pair"><Shuffle /></button>
          </div>
        </section>
      )}

      {dialog && <LabDialog mode={dialog} catalog={catalog} onClose={() => closeDialog()} openPair={source => {
        closeDialog(routeTrigger.current)
        shufflePair(source)
      }} />}
      {inspected && <AirportDetail airport={inspected} onDiscover={()=>chooseDiscovery(inspected)} onPredict={() => openTool('predict',[inspected])} onMeasure={() => openTool('measure',[inspected])} onClose={() => setInspected(null)} />}
    </main>
  )
}
