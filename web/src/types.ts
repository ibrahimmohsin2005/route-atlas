export type Airport = {id:number; code:string; city:string; name:string; country:string; lat:number; lon:number; icao?:string; elevation_ft?:number; timezone?:string; runways?:number; longest_m?:number}
export type Pair = [number,number]
export type ModelId = 'seal' | 'walkpool'
export type Metric = {roc_auc:number; average_precision:number; f1:number; accuracy:number; precision:number; recall:number; median_ms:number; p95_ms:number; size_bytes:number; confusion:number[][]}
export type Catalog = {latency_sample_count?:number; run_id:string; snapshot:string; airports:Airport[]; pairs:Pair[]; disagreement_pairs?:Pair[]; metrics:Record<ModelId,Metric>}
export type ModelResult = {score:number; label:boolean; inference_ms:number}
export type Comparison = {run_id:string; pair:Pair; models:Record<ModelId,ModelResult>; shared:Airport[]; shared_count:number}
export type Reveal = {run_id:string; pair:Pair; listed:boolean; carriers:string[]}
export type GlobeProps = {
  network?:NetworkView
  airports:Airport[]; discoveryEnabled:boolean
  measurement:Airport[]|null; onMeasure:(airport:Airport)=>void
  prediction:Airport[]|null; onPredict:(airport:Airport)=>void; predictionCommit?:number
  distanceUnit:'km'|'mi'|'nmi'
  inspect:Airport|null; onInspect:(airport:Airport)=>void
  origin:Airport; destination:Airport; comparison:Comparison|null
  showShared:boolean; partners:Airport[]; onSelectPartner:(airport:Airport)=>void
  command:{type:'in'|'out'|'reset'; id:number}|null
}

export type NetworkView = {
  mode:'discover'|'explain'
  shared?:Airport[]; destination?:Airport
  origin:Airport|null
  routes:{from:Airport;to:Airport;listed?:boolean;active?:boolean;rank?:number}[]
  onPick:(airport:Airport)=>void
  animationKey:string
}
export type Ranking = {origin:number;candidates:number;models:Record<ModelId,{id:number;score:number}[]>}
export type Recovery = {hidden:number;models:Record<ModelId,{listed:boolean[];first_rank:number|null}>}
export type Evidence = {nodes:number[];shared:number[];edges:{a:number;b:number;delta:Record<ModelId,number>}[]}
