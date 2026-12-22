import study from '../../artifacts/evaluation.json'
import {modelIds, modelNames} from './api'
import type {ModelId} from './types'

const fmt = (value:number) => value.toFixed(4)
const pct = (value:number) => (value*100).toFixed(1)+'%'
type Row = [string,(id:ModelId)=>string]

function Scores({rows}:{rows:Row[]}) {
  return <table className="metrics-table">
    <thead><tr><th scope="col">Measure</th>{modelIds.map(id=><th key={id} className={'model-'+id} scope="col">{modelNames[id]}</th>)}</tr></thead>
    <tbody>{rows.map(([name,value])=><tr key={name}><th scope="row">{name}</th>
      {modelIds.map(id=><td key={id}>{value(id)}</td>)}</tr>)}</tbody>
  </table>
}

export default function Evaluation({run}:{run:string}) {
  if (study.source_run_id !== run) return null
  const {ranking,hard_negatives:hard,geography,airport_attributes:attributes,repeated_training:training} = study
  const byOrigin = ranking.models
  return <div className="study">
    <details className="error-breakdown">
      <summary>Route discovery · {ranking.origin_count} origins</summary>
      <p>We sampled airports with at least one hidden route. Each model ranked all eligible destinations per origin. These averages give every origin equal weight.</p>
      <Scores rows={[
        ['Precision@5',id=>pct(byOrigin[id].precision_at_5)],['Recall@5',id=>pct(byOrigin[id].recall_at_5)],
        ['Precision@10',id=>pct(byOrigin[id].precision_at_10)],['Recall@10',id=>pct(byOrigin[id].recall_at_10)],
        ['Precision@20',id=>pct(byOrigin[id].precision_at_20)],['Recall@20',id=>pct(byOrigin[id].recall_at_20)],
        ['Mean reciprocal rank',id=>fmt(byOrigin[id].mrr)],
      ]}/>
      <p>Precision measures the share of suggestions listed. Recall measures the share of hidden listings found. Reciprocal rank is one divided by the position of the first hit.</p>
    </details>
    <details className="error-breakdown">
      <summary>Harder pairs and airport attributes</summary>
      <p>The matched test has {hard.positives} listed and {hard.pairs-hard.positives} unlisted pairs. Both groups share at least one neighbor and match by distance and endpoint degree ranges. Values are ROC-AUC.</p>
      <Scores rows={[
        ['Matched · original',id=>fmt(hard.models[id].roc_auc)],
        ['Matched · with attributes',id=>fmt(attributes[id].matched.roc_auc)],
        ['Full test · with attributes',id=>fmt(attributes[id].roc_auc)],
        ['Same country',id=>fmt(geography.same_country.models[id].roc_auc)],
        ['Different countries',id=>fmt(geography.different_country.models[id].roc_auc)],
        ['Up to 1,500 km',id=>fmt(geography.within_1500_km.models[id].roc_auc)],
        ['Over 4,000 km',id=>fmt(geography.over_4000_km.models[id].roc_auc)],
      ]}/>
      <p>We retrained both architectures once with coordinates and elevation. Only the two rows marked “with attributes” use these experimental inputs. The globe uses the original checkpoints. Geography groups share a worldwide training set.</p>
    </details>
    <details className="error-breakdown">
      <summary>Geography · withholding U.S. labels</summary>
      <p>We removed all U.S. training and validation pairs, then retrained on the remaining {study.country_holdout.train_count.toLocaleString()} pairs. Both evaluations use the same {study.country_holdout.pairs.toLocaleString()} test pairs with at least one U.S. airport. Reference connections stayed visible.</p>
      <Scores rows={[
        ['Original ROC-AUC',id=>fmt(study.country_holdout.original[id].roc_auc)],
        ['Labels withheld',id=>fmt(study.country_holdout.models[id].roc_auc)],
      ]}/>
    </details>
    <details className="error-breakdown">
      <summary>Repeatability and calibration</summary>
      <Scores rows={[
        ['Mean ROC-AUC',id=>fmt(training.models[id].roc_auc.mean)],
        ['Standard deviation',id=>fmt(training.models[id].roc_auc.std)],
        ['95% AUC interval',id=>study.bootstrap.models[id].roc_auc.map(fmt).join('–')],
        ['Brier score',id=>fmt(study.calibration[id].brier)],
      ]}/>
      <p>The {training.seeds.length} seeds change training and validation while keeping the test set fixed. The interval resamples test pairs {study.bootstrap.resamples.toLocaleString()} times for the original run. Pairs can share airports, so this interval may understate uncertainty.</p>
      <p>Lower Brier scores mean smaller squared errors on the balanced sample. Calibration on this sample cannot tell us the probability of service in the real world.</p>
    </details>
    <details className="error-breakdown">
      <summary>Graph baselines and WalkPool ablations</summary>
      <p>Five graph heuristics, a logistic regression fitted on those five scores and three retrained WalkPool variants on the same worldwide test pairs.</p>
      <table className="metrics-table">
        <thead><tr><th scope="col">Method</th><th scope="col">ROC-AUC</th><th scope="col">Avg. precision</th></tr></thead>
        <tbody>{Object.entries({...study.heuristics,'Logistic ensemble':study.heuristic_ensemble,...study.walkpool_ablations}).map(([name,m])=>
          <tr key={name}><th scope="row">{name.startsWith('without') ? 'WalkPool ' : ''}{name.replaceAll('_',' ')}{name.startsWith('without') && ' features'}</th><td>{fmt(m.roc_auc)}</td><td>{fmt(m.average_precision)}</td></tr>)}</tbody>
      </table>
    </details>
  </div>
}
