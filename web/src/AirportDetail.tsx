import {useEffect, useRef, useState} from 'react'
import {ArrowLeft, Minus, Plus, RotateCw, Radar, Ruler, Route} from 'lucide-react'
import type {Airport} from './types'
import AirportGlobe, {formatCoordinate} from './AirportGlobe'
import './airport.css'

const offlineMaps = import.meta.env.VITE_OFFLINE === '1'

// GoogleMapsCompatible uses Web Mercator and WMTS order z / row / column.
function mosaic(airport: Airport, zoom: number, width: number, height: number) {
  const n = 2 ** zoom
  const lat = Math.max(-85, Math.min(85, airport.lat)) * Math.PI / 180
  const x = (airport.lon + 180) / 360 * n
  const y = (1 - Math.asinh(Math.tan(lat)) / Math.PI) * n / 2
  const tileSize = 384
  const tiles = []
  for (let row = Math.floor(y-height/2/tileSize); row < y+height/2/tileSize; row++) {
    if (row < 0 || row >= n) continue
    for (let col = Math.floor(x-width/2/tileSize); col < x+width/2/tileSize; col++) {
      const key = [zoom,row,(col+n)%n].join('/')
      tiles.push({key, column:col, left: Math.round(width/2+(col-x)*tileSize), top: Math.round(height/2+(row-y)*tileSize),
        src: 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2024_3857/default/GoogleMapsCompatible/'+key+'.jpg',
        tileSize})
    }
  }
  return tiles
}

function Satellite({airport, zoom, onZoom}: {airport:Airport; zoom:number; onZoom:(step:number)=>void}) {
  const box = useRef<HTMLDivElement>(null)
  const [size,setSize] = useState({width:0,height:0})
  const [online,setOnline] = useState(() => navigator.onLine)
  const [failed,setFailed] = useState(false)
  const [attempt,setAttempt] = useState(0)
  const [loaded,setLoaded] = useState<Set<string>>(() => new Set())
  const retry = () => {
    setOnline(navigator.onLine)
    setLoaded(new Set())
    setAttempt(n=>n+1)
    setFailed(false)
  }
  useEffect(() => {
    const offline = () => setOnline(false)
    window.addEventListener('offline', offline)
    window.addEventListener('online', retry)
    const observer = new ResizeObserver(([{contentRect}]) => setSize({width:contentRect.width,height:contentRect.height}))
    observer.observe(box.current!)
    return () => {
      observer.disconnect()
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', retry)
    }
  }, [])
  const fallback = offlineMaps || !online || failed
  const tiles = size.width && size.height ? mosaic(airport,zoom,size.width,size.height) : []
  const ready = tiles.length > 0 && tiles.every(({key}) => loaded.has(key))
  useEffect(() => {
    if (ready || fallback) return
    const timer = window.setTimeout(()=>setFailed(true),15000)
    return () => window.clearTimeout(timer)
  }, [attempt,ready,fallback])

  return <div className={`satellite${fallback ? ' satellite-fallback' : ''}`} ref={box}>
    {fallback ? <AirportGlobe airport={airport}/> : tiles.map(({key,column,src,left,top,tileSize}) =>
      <img key={`${attempt}:${key}:${column}`} width={tileSize} height={tileSize} alt="" src={src}
        onLoad={()=>setLoaded(previous => previous.has(key) ? previous : new Set(previous).add(key))}
        onError={()=>setFailed(true)} style={{left,top}} referrerPolicy="no-referrer" />)}
    <div className="satellite-pin"><span>{airport.code}</span></div>
    {fallback ? <>
      <div className="regional-label">Regional view <span>{formatCoordinate(airport.lat,'N','S')} · {formatCoordinate(airport.lon,'E','W')}</span></div>
      <div className="regional-status">
        <span role="status">{offlineMaps ? 'Offline maps' : 'Satellite imagery unavailable'}</span>
        {!offlineMaps && <button onClick={retry}><RotateCw size={14}/> Retry</button>}
      </div>
      <small className="tile-credit">NASA Earth Observatory · Blue Marble, July 2004</small>
    </> : <>
      {!ready && <div role="status" className="satellite-message">Loading satellite imagery…</div>}
      <div className="tile-tools">
        <button aria-label="Zoom in on airport" disabled={zoom>=14} onClick={()=>onZoom(1)}><Plus size={18}/></button>
        <button aria-label="Zoom out from airport" disabled={zoom<=10} onClick={()=>onZoom(-1)}><Minus size={18}/></button>
      </div>
      <small className="tile-credit"><a target="_blank" rel="noreferrer" href="https://cloudless.eox.at">EOxCloudless</a> by EOX IT Services GmbH · Modified Copernicus Sentinel data 2024 · <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noreferrer">CC BY-NC-SA 4.0</a></small>
    </>}
  </div>
}

export default function AirportDetail({airport, onClose, onMeasure, onPredict, onDiscover}: {onDiscover:()=>void; airport:Airport; onClose:()=>void; onMeasure:()=>void; onPredict:()=>void}) {
  const modal = useRef<HTMLDialogElement>(null)
  const [zoom,setZoom] = useState(13)
  useEffect(()=>{
    const element = modal.current!
    element.showModal()
    return ()=>element.close()
  },[])
  return <dialog className="airport-view" ref={modal} aria-label={airport.name} onCancel={onClose}>
    <div className="aerial-stage">
      <Satellite key={`${airport.code}:${zoom}`} airport={airport} zoom={zoom} onZoom={step=>setZoom(previous=>previous+step)}/>
      <button className="back-earth" onClick={onClose}><ArrowLeft size={18}/> Back to globe</button>
    </div>
    <section className="airport-facts">
      <div className="airport-identity"><strong>{airport.code}</strong><span>{airport.icao}</span></div>
      <h2>{airport.name}</h2>
      <p>{[airport.city,airport.country].filter(Boolean).join(' · ')}</p>
      <div className="airport-actions">
        <button className="action-button" onClick={onPredict}><Route size={18}/> Predict from {airport.code}</button>
        <button className="nav-text discover-toggle" onClick={onDiscover}><Radar size={18}/> Discover from {airport.code}</button>
        <button className="measure-toggle" onClick={onMeasure}><Ruler size={18}/> Measure from {airport.code}</button>
      </div>
      <dl>
        <div><dt>Coordinates</dt><dd>{formatCoordinate(airport.lat,'N','S')}<br/>{formatCoordinate(airport.lon,'E','W')}</dd></div>
        {airport.elevation_ft != null && <div><dt>Elevation</dt><dd>{airport.elevation_ft.toLocaleString()} ft</dd></div>}
        {airport.runways && <div><dt>Runways</dt><dd>{airport.runways}</dd></div>}
        {airport.longest_m && <div><dt>Longest runway</dt><dd>{airport.longest_m.toLocaleString()} m</dd></div>}
        {airport.timezone && <div><dt>Time zone</dt><dd>{airport.timezone.replaceAll('_',' ')}</dd></div>}
      </dl>
      <small>Airport data · OpenFlights and <a href="https://ourairports.com/data/" target="_blank" rel="noreferrer">OurAirports</a></small>
    </section>
  </dialog>
}
