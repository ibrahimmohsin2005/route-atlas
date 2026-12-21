import {ArrowRight, ChevronUp, MousePointer2, RotateCcw, Route, Search, X} from 'lucide-react'
import {useMemo} from 'react'
import {AirportSearch, type AirportField} from './AirportPicker'
import {distanceKm, formatDistance} from './distance'
import type {Airport, GlobeProps} from './types'

type Unit = GlobeProps['distanceUnit']
const units = {km: 'Kilometres', mi: 'Miles', nmi: 'Nautical miles'} as const

export default function PairDock({mode, onPredict, points, airports, unit, setUnit, field, setField, onChange, onExit}: {
  mode:'measure'|'predict'; onPredict:(a:Airport,b:Airport)=>void
  points: Airport[]; airports: Airport[]; unit: Unit; setUnit: (unit:Unit)=>void
  field: AirportField|null; setField: (field:AirportField|null)=>void
  onChange: (airports:Airport[])=>void; onExit: ()=>void
}) {
  const predicting = mode === 'predict'
  const [start,end] = points
  const current = field === 'origin' ? start : end
  const other = field === 'origin' ? end : start
  const candidates = useMemo(() => airports.filter(a => a.id !== other?.id), [airports,other])
  function choose(airport: Airport) {
    if (field === 'origin') {
      onChange(end ? [airport,end] : [airport])
      setField(end ? null : 'destination')
    } else if (start) {
      onChange([start,airport])
      setField(null)
    }
  }
  function endpoint(side:AirportField, value:Airport|undefined, letter:string, label:string) {
    return <button className="measure-field" aria-expanded={field === side} aria-haspopup="dialog"
      aria-label={label + (value ? ', ' + value.code + ' ' + value.city : '')}
      onClick={()=>setField(field === side ? null : side)} disabled={side === 'destination' && !start}>
      <span className="point-letter">{letter}</span>
      <span>{value ? <><strong>{value.code}</strong><small>{value.city}</small></> : label}</span>
      {value ? <ChevronUp size={15}/> : <Search size={15}/>}
    </button>
  }
  return (
    <section className={`dock-wrap measure-wrap${predicting ? ' predict-wrap' : ''}`} aria-label={predicting ? 'Predict a route' : 'Measure distance'}>
      {field ? (
        <section className="airport-picker glass" role="dialog" aria-label={predicting ? 'Choose prediction airport' : 'Choose measurement airport'}>
          <div className="picker-heading">
            <h2>{field === 'origin' ? 'First airport' : 'Second airport'}</h2>
            <button className="icon-button" onClick={()=>setField(null)} aria-label="Close airport picker"><X size={17}/></button>
          </div>
          <AirportSearch options={candidates} field={field} current={current} onSelect={choose}/>
        </section>
      ) : !end && !predicting && (
        <div className="dock-notices" role="status">
          <p className="dock-notice glass"><MousePointer2 size={14}/> {start ? 'Choose another airport on the globe or search below' : 'Pick two airports on the globe or search below'}</p>
        </div>
      )}
      <div className="measure-dock glass">
        <div className="measure-pair">
          {endpoint('origin',start,'A','First airport')}
          <ArrowRight size={16}/>
          {endpoint('destination',end,'B','Second airport')}
        </div>
        {predicting ? <>
          <div className="predict-step" role="status">
            <strong>{start ? 'Pick a second airport' : 'Pick your first airport'}</strong>
            <span>{start ? 'SEAL and WalkPool will run automatically' : 'Click the globe or search by name'}</span>
          </div>
          <button className="icon-button exit-predict" aria-label="Cancel prediction" title="Cancel prediction" onClick={onExit}><X/></button>
        </> : <>
        <div className="reading" aria-live="polite">
          <small>Great-circle distance</small>
          <output>{end ? formatDistance(distanceKm(start,end), unit) : '—'}</output>
        </div>
        <div className="units" role="group" aria-label="Distance units">
          {(Object.keys(units) as Unit[]).map(u => <button key={u} aria-label={units[u]} title={units[u]}
            aria-pressed={unit===u} onClick={()=>setUnit(u)}>{u}</button>)}
        </div>
        {end && <button className="action-button predict-measured" title="Predict this route" aria-label="Predict this route" onClick={() => onPredict(start,end)}>
          <Route size={18}/><span>Predict</span>
        </button>}
        <button className="icon-button reset-measure" disabled={!start} aria-label="Clear measurement" title="Clear measurement"
          onClick={()=>{setField(null); onChange([])}}><RotateCcw/></button>
        <button className="icon-button exit-measure" aria-label="Exit measurement" title="Exit measurement" onClick={onExit}><X/></button>
        </>}
      </div>
    </section>
  )
}
