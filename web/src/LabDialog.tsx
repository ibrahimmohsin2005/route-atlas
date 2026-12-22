import Evaluation from './Evaluation'
import {ArrowUpRight, X} from 'lucide-react'
import {useEffect, useRef} from 'react'
import {formatLatency, modelIds, modelNames} from './api'
import type {Catalog, Metric} from './types'

export type DialogMode = 'benchmarks' | 'method'
export type BenchmarkSelection = 'random' | 'disagreement'

const metricRows: {key: keyof Omit<Metric, 'confusion'>; label: string; format: (value: number) => string}[] = [
  {key: 'roc_auc', label: 'ROC-AUC', format: value => value.toFixed(4)},
  {key: 'average_precision', label: 'Average precision', format: value => value.toFixed(4)},
  {key: 'f1', label: 'F1', format: value => value.toFixed(4)},
  {key: 'accuracy', label: 'Accuracy', format: value => value.toFixed(4)},
  {key: 'precision', label: 'Precision', format: value => value.toFixed(4)},
  {key: 'recall', label: 'Recall', format: value => value.toFixed(4)},
  {key: 'median_ms', label: 'Median CPU inference', format: formatLatency},
  {key: 'p95_ms', label: 'p95 CPU inference', format: formatLatency},
  {key: 'size_bytes', label: 'Model file', format: value => `${(value / 1024).toLocaleString(undefined, {maximumFractionDigits: 0})} KiB`},
]

function Benchmarks({catalog, openPair}: {catalog: Catalog | null; openPair: (selection: BenchmarkSelection) => void}) {
  if (!catalog) return <p className="dialog-summary">The benchmark will appear when the dataset connects.</p>
  const {metrics} = catalog
  const auc = metrics.seal.roc_auc - metrics.walkpool.roc_auc
  const latency = metrics.seal.median_ms - metrics.walkpool.median_ms
  const ranking = auc === 0 ? 'The models tied on ROC-AUC' : `${auc > 0 ? 'SEAL' : 'WalkPool'} achieved the higher ROC-AUC`
  const timing = latency === 0 ? 'The models tied on median inference latency' : `${latency < 0 ? 'SEAL' : 'WalkPool'} had the lower median inference latency`
  const latencyContext = catalog.latency_sample_count ? ` over ${catalog.latency_sample_count.toLocaleString()} timed CPU requests` : ' in the CPU benchmark'

  return (
    <>
      <p className="dialog-summary">{ranking} across {catalog.pairs.length.toLocaleString()} held-out airport pairs. {timing}{latencyContext}.</p>
      <p className="benchmark-context">Results from Route Atlas’s compact CPU adaptations of SEAL and WalkPool.</p>
      <div className="metrics-wrap">
        <table className="metrics-table">
          <thead><tr><th scope="col">Metric</th>{modelIds.map(id => <th scope="col" key={id} className={`model-${id}`}>{modelNames[id]}</th>)}</tr></thead>
          <tbody>{metricRows.map(({key, label, format}) => (
            <tr key={key}><th scope="row">{label}</th>{modelIds.map(id => <td key={id}>{format(metrics[id][key])}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
      <details className="error-breakdown">
        <summary>Confusion matrices</summary>
        <div className="error-columns">
          {modelIds.map(id => {
            const [[trueNegative, falsePositive], [falseNegative, truePositive]] = metrics[id].confusion
            return (
              <section key={id}><h3 className={`model-${id}`}>{modelNames[id]}</h3><dl>
                <div><dt>Correctly listed</dt><dd>{truePositive.toLocaleString()}</dd></div>
                <div><dt>Correctly unlisted</dt><dd>{trueNegative.toLocaleString()}</dd></div>
                <div><dt>False listings</dt><dd>{falsePositive.toLocaleString()}</dd></div>
                <div><dt>Missed listings</dt><dd>{falseNegative.toLocaleString()}</dd></div>
              </dl></section>
            )
          })}
        </div>
      </details>
      <Evaluation run={catalog.run_id}/>
      <div className="benchmark-actions">
        <button className="action-button secondary-action" onClick={() => openPair('random')}>Open a test pair <ArrowUpRight size={17} /></button>
        {Boolean(catalog.disagreement_pairs?.length) && (
          <button className="action-button" onClick={() => openPair('disagreement')}>Open a disagreement <ArrowUpRight size={17} /></button>
        )}
      </div>
      <p className="benchmark-run">{catalog.snapshot}<small>Run {catalog.run_id}</small></p>
    </>
  )
}

function Method({catalog}: {catalog: Catalog | null}) {
  return (
    <>
      <p className="dialog-summary">Was a nonstop connection between these two airports listed in the historical dataset?</p>
      <div className="method-models">
        <section>
          <h3 className="model-seal"><span className="model-line" />SEAL</h3>
          <p>Labels nearby airports by their distances to the two endpoints. A graph classifier with SortPooling scores the connection.</p>
          <a href="https://proceedings.neurips.cc/paper/2018/hash/53f0d7c537d99b3824f0f99d62ea2428-Abstract.html" target="_blank" rel="noreferrer">Zhang and Chen · NeurIPS 2018 <ArrowUpRight size={14} /></a>
        </section>
        <section>
          <h3 className="model-walkpool"><span className="model-line" />WalkPool</h3>
          <p>Uses learned transition weights to compare short walks with and without the candidate connection. The walk features help score that connection.</p>
          <a href="https://openreview.net/forum?id=CCu6RcUMwK0" target="_blank" rel="noreferrer">Pan, Shi and Dokmanić · ICLR 2022 <ArrowUpRight size={14} /></a>
        </section>
      </div>
      <section className="method-context">
        <h3>Compact CPU adaptations</h3>
        <p>Both implementations use bounded one-hop neighborhoods and local node features. SEAL uses structural labels and degree features. WalkPool uses one attention head and walks of two to four steps.</p>
      </section>
      <section className="method-context">
        <h3>Route Atlas experiments</h3>
        <p>Discover ranks pair scores from a single airport. Explain hides one neighboring connection at a time and repeats the prediction. Mint markers identify shared neighbors. The highlighted line shows the link under test.</p>
        <p>These are project extensions. WalkPool’s own comparison adds and removes the target link. The published studies report link prediction on benchmark networks, including USAir.</p>
      </section>
      <section className="method-context">
        <h3>Reading the predictions</h3>
        <p>Predict scores any two airports. Both models see the same network with the selected link removed. A score of 0.50 or greater predicts a listing. Balanced test sampling makes these scores unsuitable as real-world flight probabilities.</p>
        <p>Only held-out test pairs count toward the benchmark. Exploratory pairs may have been used in training.</p>
        <p>The record reveal checks for a zero-stop listing in either direction. The snapshot cannot establish current service. Shared airports are common neighbors in the reference graph.</p>
        {catalog && <p className="muted-text">{catalog.snapshot}</p>}
      </section>
    </>
  )
}

export default function LabDialog({mode, catalog, onClose, openPair}: {
  mode: DialogMode; catalog: Catalog | null; onClose: () => void; openPair: (selection: BenchmarkSelection) => void
}) {
  const element = useRef<HTMLDialogElement>(null)
  useEffect(() => { element.current?.showModal() }, [])

  return (
    <dialog ref={element} className="lab-dialog glass" aria-labelledby="lab-dialog-title"
      onCancel={event => { event.preventDefault(); onClose() }}
      onClick={event => { if (event.target === event.currentTarget) onClose() }}>
      <div className="dialog-inner">
        <header className="dialog-heading">
          <h2 id="lab-dialog-title">{mode === 'benchmarks' ? 'Benchmarks' : 'Method'}</h2>
          <button className="icon-button" onClick={onClose} aria-label="Close dialog"><X size={22} /></button>
        </header>
        {mode === 'benchmarks' ? <Benchmarks catalog={catalog} openPair={openPair} /> : <Method catalog={catalog} />}
      </div>
    </dialog>
  )
}
