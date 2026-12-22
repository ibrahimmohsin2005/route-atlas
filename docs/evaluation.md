# Worldwide supplementary evaluation

For worked examples, see chapters 13–22 of the [learner’s guide](LEARNERS_GUIDE.md). Chapter 14 reconstructs precision and recall from the confusion matrices. Chapter 20 shows why retrieval precision has a different denominator. [Saved results](../artifacts/evaluation.json) · [Scope of the two papers](paper-scope.md)

Run from the repository root after installing the project dependencies and preparing the worldwide data and checkpoints.

```sh
python -m src.evaluate
python -m pytest -q tests/test_evaluation.py
```

The command reads `data/world.json` and the checkpoint pair in `artifacts/world/`. It checks the split digest and source run ID, then writes `artifacts/evaluation.json`. The default evaluates 48 origins. Use `--origins` to change the sample size, or `--data`, `--checkpoints` and `--output` to set paths. The benchmark runs on one CPU thread with deterministic PyTorch operations. Floating-point results can vary with library and hardware versions.

## Protocol

- **Published evaluation precedents.** SEAL compares route-independent graph heuristics including common neighbors, Adamic–Adar, Jaccard, resource allocation and preferential attachment. The worldwide benchmark scores those five heuristics on the frozen reference graph and reports ROC AUC and average precision for the existing test rows. The heuristics have no fitted parameters. WalkPool’s feature-group analysis motivates the retrained ablations, and its mean squared error objective motivates measurement of Brier score here. [SEAL §5](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf) and [WalkPool paper](https://openreview.net/pdf?id=CCu6RcUMwK0)
- **Fitted baseline.** [SEAL §5, Table 1](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf#page=8) includes a logistic ensemble of eight heuristics. Our smaller comparison fits logistic regression to the five local scores above. Feature scaling and regression use the same 6,468 seed-42 fitting rows as the neural networks. No validation or test labels enter the fit. The fitted baseline appears only in evaluation.
- **Fixed split, three seeds.** The source checkpoints supply the original seed result. Two retrainings per model keep the reference graph and train/test partition fixed. Each seed controls initialization, minibatch order, and a stratified 15% validation subset of the training partition. The report includes individual ROC AUC and average precision along with their mean and sample standard deviation. This worldwide extension measures optimization and validation-selection variability conditional on one data split. The separate USAir experiment uses the published split files.
- **Test-score uncertainty.** The 95% percentile intervals use 1,000 bootstrap replicates of the original checkpoint scores with paired resampling within each class. These intervals condition on the checkpoints, dataset and test class balance. Rows share airports, so the usual independent-row assumption may understate uncertainty. The intervals do not account for graph split variability, model training variability or incomplete archive coverage.
- **Calibration.** The Brier score is the mean squared error of sigmoid scores against the test labels. A constant score of 0.5 gives 0.25 on this binary test. Ten equal-width bins report count, mean score and observed listed fraction, including score 1 in the last bin. An empty bin has null means. These diagnostics measure calibration against the balanced retrospective test sample.
- **Matched hard negatives.** Only test rows with a shared reference neighbor are eligible. Within each stratum, select equal numbers of listed and unlisted pairs without replacement using the evaluation seed. Strata are the sorted endpoint reference-degree bands (cutoffs 2, 5, 15 and 50) and geographic distance bands (cutoffs 500, 1,500 and 4,000 km). A cutoff belongs to the upper band. The report records the sampled zero-based test row indices. Test labels define the matched subset after fitting. Shared neighbors and comparable distance and endpoint degrees yield a more plausible comparison group than unrestricted sampled unlisted pairs. Archive coverage still limits the meaning of an unlisted label.
- **Geography.** Great-circle distance uses airport coordinates and a mean Earth radius of 6,371.0088 km. The report provides independent breakdowns by pair distance and by whether the endpoint country strings match. Each cohort includes its test count and listed count. Average precision reflects each cohort's listed fraction.
- **Country label holdout.** Remove every original training row with either endpoint in the United States, including both labels and cross-border pairs. Then make the stratified fitting and validation subsets from the remaining rows and retrain both original models at seed 42. Evaluate on the same U.S.-incident rows of the original worldwide test partition and compare against the original checkpoints on exactly that subset. The frozen structural reference graph still contains its 2,374 original U.S.-incident edges and retains all airport nodes. This is a transductive label holdout with visible reference structure. The test rows remain outside fitting, validation, and the reference graph.
- **WalkPool ablations.** Starting from the original seed and training settings, separately remove endpoint return-probability features (node), endpoint-to-endpoint walk probabilities (link), or trace differences (graph). Retain the raw candidate attention feature in each variant. Each experiment retrains attention, message passing and the classifier with the retained features. This applies the published feature-group idea to Route Atlas's bounded local WalkPool implementation.
- **Airport attribute input variants.** A separate original-seed run per model adds three unit-vector coordinate components and elevation in units of 10,000 ft as node inputs. The coordinates and elevation come from `airports_mod.dat` inside `data/raw/airports.zip`, the same distributed worldwide snapshot used by `src.prepare` to build the catalog. The parser validates geographic ranges and reads elevation as integer feet. All 3,283 airports in the evaluated catalog have elevation values. All other graph extraction, targets, split boundaries and training settings are retained. The variants are scored on the full test set and the same 216 matched rows used for the original checkpoints. This retrospective experiment measures the effect of geographic and elevation inputs supplied by the catalog. It does not establish when the metadata was available.
- **Destination ranking.** With the evaluation seed, uniformly sample up to 48 catalog airports incident to a listed test pair. For each origin score all other catalog IDs after excluding reference edges and both labels from the training partition. Relevant destinations are that origin's listed test neighbors. Rank by descending score, using ascending destination airport ID for ties. Precision@5/10/20 divides by the smaller of the cutoff and available candidates, and recall@5/10/20 divides by the number of listed test destinations. MRR averages the reciprocal ranks of the first relevant destination. Metrics are macro-averaged across origins. The report records origin IDs and their candidate and relevant counts. This is a retrospective retrieval task in which remaining archive-unlisted pairs count as nonrelevant. Origins without a held-out listing are outside the sampling frame.

The worldwide experiments use archival listing labels and a random graph split. Their results describe held-out archival links under the tested sampling protocols. They do not establish performance on future route changes.

## Worldwide results

Source run `28beba1ffd1eaeea` used 7,610 balanced held-out pairs. Values below are rounded. The JSON includes per-seed estimates, reliability bins, geography cohorts and ranking cutoffs.

| Measure | SEAL | WalkPool |
| --- | ---: | ---: |
| Source ROC AUC (95% row-bootstrap interval) | 0.9674 (0.9638–0.9706) | 0.9813 (0.9786–0.9835) |
| Three-seed ROC AUC mean ± sample SD | 0.9722 ± 0.0068 | 0.9814 ± 0.0003 |
| Three-seed average precision mean ± sample SD | 0.9740 ± 0.0057 | 0.9824 ± 0.0005 |
| Balanced test Brier score | 0.0663 | 0.0526 |
| Matched ROC AUC (108 listed and 108 unlisted) | 0.6583 | 0.8221 |
| Destination MRR (48 origins, 156,454 ordered candidates) | 0.2929 | 0.3553 |
| Destination precision@5 | 0.1500 | 0.1500 |
| Destination recall@5 | 0.2205 | 0.2599 |
| Destination precision@10 | 0.1250 | 0.1271 |
| Destination recall@10 | 0.3071 | 0.4014 |
| Destination precision@20 | 0.0917 | 0.0948 |
| Destination recall@20 | 0.3371 | 0.4656 |
| ROC AUC with airport attribute inputs | 0.9838 | 0.9918 |
| Matched ROC AUC with airport attribute inputs | 0.7561 | 0.8290 |
| Matched average precision with airport attribute inputs | 0.7566 | 0.8030 |

Resource allocation led the five individual heuristics on ROC AUC and average precision (0.9056 and 0.9070). The logistic ensemble scored 0.9016 and 0.9348 respectively. On the matched 216 pairs its ROC AUC was 0.7305, above SEAL (0.6583) and below WalkPool (0.8221). WalkPool's retrained test ROC AUC was 0.9804 without node walk features, 0.9797 without link walk features, and 0.9817 without graph walk features. The single-seed ablations support descriptive comparisons. Their small score differences require additional runs to assess seed sensitivity.

The U.S.-incident cohort contains 2,067 test pairs, including 799 listed pairs. After excluding U.S.-incident labels, 5,614 rows remain for fitting and validation.

| U.S.-incident test cohort | SEAL | WalkPool |
| --- | ---: | ---: |
| Original checkpoints ROC AUC | 0.9710 | 0.9864 |
| Original checkpoints average precision | 0.9630 | 0.9818 |
| U.S. label holdout ROC AUC | 0.9759 | 0.9860 |
| U.S. label holdout average precision | 0.9673 | 0.9807 |
