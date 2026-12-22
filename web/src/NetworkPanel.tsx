import {ArrowUpRight, Check, Eye, LoaderCircle, Radar, ScanSearch, Search, X} from 'lucide-react'
import {useEffect, useMemo, useState} from 'react'
import {AirportSearch} from './AirportPicker'
import {discover, explain, formatError, modelIds, modelNames, recover, request} from './api'
import type {Airport, Catalog, Comparison, Evidence, ModelId, NetworkView, Ranking, Recovery} from './types'

export type NetworkTool = {mode:'discover'; origin:Airport|null} | {mode:'explain'; origin:Airport; destination:Airport; comparison:Comparison}
type Index = {airports:Map<number,Airport>; all:Airport[]}
type Data = {ranking:Ranking;recovery?:Recovery} | {evidence:Evidence}
type Response = {tool:NetworkTool;data?:Data;error?:string;pending?:boolean}
const limits = [5,10,20]
const percent = (n:number) => (n*100).toFixed(1).replace(/\.0$/,'')+'%'
const signed = (n:number) => n === 0 ? '0.0000' : (n>0?'+':'−')+(Math.abs(n)<.00005?'<0.0001':Math.abs(n).toFixed(4))

export function useNetwork(tool:NetworkTool|null, catalog:Catalog|null, index:Index|null,
  choose:(airport:Airport|null)=>void, compare:(a:Airport,b:Airport)=>void, close:()=>void) {
  const [model,setModel] = useState<ModelId>('walkpool')
  const [limit,setLimit] = useState(10)
  const [focus,setFocus] = useState<number|null>(null)
  const [response,setResponse] = useState<Response|null>(null)
  const [retry,setRetry] = useState(0)
  const [revealFor,setRevealFor] = useState<NetworkTool|null>(null)
  const showingRecords = !!tool && revealFor === tool
  const result = tool && response?.tool === tool ? response : null
  const data = result?.data
  const ranking = data && 'ranking' in data ? data.ranking : undefined
  const recovery = data && 'ranking' in data ? data.recovery : undefined
  const evidence = data && 'evidence' in data ? data.evidence : undefined
  const ordered = useMemo(() => evidence?.edges.slice().sort((a,b) =>
    Math.abs(b.delta[model])-Math.abs(a.delta[model])) ?? [],[evidence,model])

  useEffect(() => {
    setFocus(null)
    if (!tool || !catalog || !tool.origin) {
      setResponse(null)
      return
    }
    const controller = new AbortController()
    const origin = tool.origin.id
    let current = true
    const prior = showingRecords && ranking ? {ranking} : undefined
    setResponse({tool,pending:true,data:prior})
    request<Data>(controller, async signal => {
      if (tool.mode === 'explain') return {evidence:await explain(signal,[origin,tool.destination.id],catalog)}
      if (prior) return {...prior,recovery:await recover(signal,prior.ranking,catalog.run_id)}
      return {ranking:await discover(signal,origin,catalog)}
    },()=>{}).then(data => {
      if (current) setResponse({tool,data})
    }).catch(error => {
      if (current) setResponse({tool,data:prior,error:formatError(error)})
    })
    return () => {current = false; controller.abort()}
  },[tool,catalog,retry,showingRecords])

  if (!tool || !catalog || !index) return {}
  const airport = (id:number) => index.airports.get(id)!
  const explore = tool.mode === 'discover'
  const origin = tool.origin
  const rows = ranking?.models[model].slice(0,limit) ?? []
  const record = recovery?.models[model]
  const hits = record?.listed.slice(0,limit).filter(Boolean).length ?? 0
  const active = focus ?? (explore ? -1 : 0)
  const network:NetworkView = {
    mode:tool.mode,origin,onPick:choose,shared:evidence?.shared.map(airport),destination:explore ? undefined : tool.destination,
    animationKey:[tool.mode,origin?.id,model,limit,ranking?.origin,evidence?.nodes.length].join('-'),
    routes:explore ? rows.map((row,i) => ({
      from:origin!,to:airport(row.id),active:i===active,rank:i+1,listed:record?.listed[i],
    })) : ordered.map(({a,b},i) => ({from:airport(a),to:airport(b),active:i===active})),
  }
  const heading = explore ? 'Route discovery' : 'Explain prediction'
  const panel = <aside className={'network-panel glass model-'+model} aria-label={heading}>
    <header>
      {explore ? <Radar size={19}/> : <ScanSearch size={19}/>}
      <h2>{heading}</h2>
      <button className="icon-button" aria-label={'Close '+heading.toLowerCase()} onClick={close}><X/></button>
    </header>
    {!origin && <div className="network-search">
      <p>Select one airport on Earth or search below. Both models will rank its missing links.</p>
      <AirportSearch field="origin" options={index.all} onSelect={choose}/>
    </div>}
    {origin && <>
      <div className="network-origin">
        <div><strong>{origin.code}{!explore && ' ↔ '+tool.destination.code}</strong>
          <span>{explore ? [origin.city || origin.name,origin.country].join(', ') :
            'Base score '+tool.comparison.models[model].score.toFixed(4)}</span></div>
        {explore && <button className="icon-button" onClick={()=>choose(null)} aria-label="Change discovery origin"><Search/></button>}
      </div>
      <div className="network-controls">
        <div className="model-switch" role="group" aria-label="Choose model">
          {modelIds.map(id => <button key={id} className={'model-'+id} aria-pressed={model===id}
            onClick={()=>{setModel(id);setFocus(null)}}>{modelNames[id]}</button>)}
        </div>
        {explore && <label className="rank-limit">Top {limit}<input type="range" aria-label="Destination count" min="0" max="2" step="1"
          value={limits.indexOf(limit)} aria-valuetext={'Top '+limit}
          onChange={e=>{setLimit(limits[Number(e.target.value)]);setFocus(null)}}/></label>}
      </div>
      {(!result || result.pending) && !data && <div className="network-wait" role="status"><LoaderCircle size={17} className="spinner"/>
        {explore?'Scoring every eligible destination…':'Rescoring without each link…'}</div>}
      {result?.error && <div className="network-error" role="alert">{result.error}
        <button className="nav-text" onClick={()=>setRetry(i=>i+1)}>Retry</button></div>}
      {ranking && <>
        <div className="network-caption"><span>{ranking.candidates.toLocaleString('en-US')} candidates</span><span>Score</span></div>
        <div className="network-list" key={model+limit+origin.id} onMouseLeave={()=>setFocus(null)}>
          {rows.map(({id,score},i)=>{
            const dest = airport(id)
            const listed = record?.listed[i]
            return <button key={id} className="rank-row" data-listed={listed} onMouseEnter={()=>setFocus(i)} onFocus={()=>setFocus(i)}
              onBlur={()=>setFocus(null)} onClick={()=>compare(origin,dest)} title={'Compare '+origin.code+' and '+dest.code}>
              <span className="rank-number">{String(i+1).padStart(2,'0')}</span>
              <b>{dest.code}</b><span className="rank-city">{dest.city || dest.name}</span>
              <span className="rank-score">{score.toFixed(4)}</span>
              {listed === undefined ? <ArrowUpRight size={14}/> : listed ? <Check aria-label="Listed" size={15}/> : <X aria-label="Unlisted" size={15}/>}
            </button>
          })}
        </div>
        {recovery && record ? <footer className="recovery" aria-live="polite">
          <div><strong>{hits} of {rows.length} listed</strong><span>{recovery.hidden} hidden routes</span></div>
          <dl><div><dt>Precision@{limit}</dt><dd>{rows.length ? percent(hits/rows.length) : '—'}</dd></div>
            <div><dt>Recall@{limit}</dt><dd>{recovery.hidden ? percent(hits/recovery.hidden) : '—'}</dd></div>
            <div title="Rank of the first hidden listing across all candidates"><dt>First hit</dt><dd>{record.first_rank ? '#'+record.first_rank : '—'}</dd></div></dl>
        </footer> : !result?.error && <button className="action-button" disabled={result?.pending} onClick={()=>setRevealFor(tool)}>
          <Eye size={16}/>{result?.pending ? 'Checking records…':'Reveal records'}</button>}
        <small>Known links and training pairs excluded. Select a destination to compare both models.</small>
      </>}
      {evidence && !explore && <>
        <p className="evidence-note">{evidence.nodes.length} airports · {evidence.shared.length} shared · {ordered.length} links in the input.
          {' '}Each test hides one link and rebuilds the neighborhood. Positive values mean the original link raised the score.</p>
        {ordered.length ? <>
          <div className="network-caption"><span>Link removed</span><span>Score impact</span></div>
          <div className="network-list" key={model} onMouseLeave={()=>setFocus(null)}>
            {ordered.map(({a,b,delta},i)=><button key={a+'-'+b} className="impact-row" aria-pressed={active===i}
              onMouseEnter={()=>setFocus(i)} onFocus={()=>setFocus(i)} onClick={()=>setFocus(i)}>
              <b>{airport(a).code} <span>↔</span> {airport(b).code}</b>
              <span className="impact-track"><i style={{width:Math.abs(delta[model]/(ordered[0].delta[model]||1))*100+'%'}}/></span>
              <span className="impact-value" data-negative={delta[model]<0}>{signed(delta[model])}</span>
            </button>)}
          </div>
          <div className="impact-detail" aria-live="polite">{ordered[active] && <>
            Without {airport(ordered[active].a).code}–{airport(ordered[active].b).code}
            <strong>{(tool.comparison.models[model].score-ordered[active].delta[model]).toFixed(4)}</strong>
          </>}</div>
        </> : <p>No neighboring links are available to remove for this pair.</p>}
        <small>This tests model sensitivity. It cannot establish why an airline operated a route.</small>
      </>}
    </>}
  </aside>
  return {network,panel}
}
