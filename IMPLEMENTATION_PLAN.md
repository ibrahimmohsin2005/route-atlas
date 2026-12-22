# Route Atlas implementation plan and delivery record

**Ibrahim Mohsin · 24108162** / **Talha Zubair · 24108188**

**22 December 2026 · Local implementation and review complete**

Route Atlas tests whether two graph neural networks can recover nonstop listings held out from an archival airport network. The Three.js globe shows both predictions before revealing the historical record. A listing in either direction counts as one undirected edge. All findings concern the snapshot and the tested sampling protocols.

## Instructor decision and classroom hand-in

The written assignment requires instructor approval of both papers before proceeding. The [paper proposal](Route_Atlas_Paper_Proposal.pdf) requests that decision and discloses the existing local work. Instructor approval and submission remain unconfirmed. The brief specifies a 10-minute class presentation, suggests four weeks and gives no calendar deadline. An earlier checklist mentioned a waiver and five-minute slot. Treat those as unconfirmed until the instructor confirms them.

| Required hand-in | Status |
| --- | --- |
| 6–10 page PDF with introduction, paper summaries, comparison table, setup, findings, discussion, conclusion and references | [Local report](course/Route_Atlas_Report.pdf) |
| Reproducible training and evaluation notebook or repository | [Notebook](notebooks/Route_Atlas.ipynb) and private source |
| Two Hugging Face model URLs with cards and working Space URL | Local staged artifacts and cards. Public links pending. |
| Three.js source repository with README and a live website URL | [Local setup](README.md). GitHub has been private. Live URL pending. |
| 2–3 minute video showing the live comparison, reveal and findings | [Local MP4](course/Route_Atlas_Demo.mp4) |
| Slides for the 10-minute presentation | [Local slides](course/Route_Atlas_Slides.pptx) and [presenter notes](course/Presenter_Notes.md) |

The original rubric allocates 20 points each to paper research, evaluation, model hosting and Three.js integration, and 10 points each to documentation and presentation. Animated arcs and 3D labels address the optional visual bonus of up to five points. VR is optional.

## Design and release history

- **20 December.** Local release review accepted the paper adaptations, shared data split, paired API, globe and course artifacts. The approved concept centered Earth and distinguished SEAL with a solid mint arc and WalkPool with a dashed apricot arc. The report, notebook and globe share run `28beba1ffd1eaeea`. The [desktop concept](design/route-atlas-globe.png) and [phone concept](design/route-atlas-globe-mobile.png) retain the original illustrative design.
- **21 December.** Hover and touch inspection, local imagery and the three-unit great-circle ruler expanded exploration. Predict opened selection to all 5,387,403 distinct unordered pairs across 3,283 airports. The local Gradio and Vite stack gained an offline startup option. Browser review covered desktop and emulated phones, including width 320 and 390 px.
- **22 December.** Added one-origin discovery, separate record recovery and pair-level edge sensitivity with the original models. Supplemented the fixed benchmark with hard negatives, multiple seeds, geographic cohorts, a U.S. label holdout and offline airport-attribute retraining. Workers implemented bounded tasks, with the lead reviewing, integrating and running focused checks.

## Delivered experience

| Interaction | Behavior and evidence |
| --- | --- |
| **Predict and reveal** | Pick or search for two distinct airports. Both masked model scores appear before the separate archive reveal. The 0.50 classification threshold applies to full-precision scores. The benchmark retains its fixed 7,610 held-out pairs. Free exploration can include pairs used in training. [Comparison](docs/screens/route-predicted.png) |
| **Discover and recover** | Rank destinations for a single origin with either model and top 5, 10 or 20 controls. Exclude the origin, reference neighbors, and both classes of training pairs including validation. Resolve equal scores by destination airport ID. A separate lookup marks recovered historical listings. [Discovery](docs/screens/route-discovery.png) |
| **Explain prediction** | Remove one visible edge at a time and rerun the live models on the rebuilt bounded input. Changes measure sensitivity under that intervention and may interact. The full-reference shared-neighbor count can exceed the displayed input count. [Sensitivity](docs/screens/route-explain.png) |
| **Measure and inspect** | Great-circle estimates in kilometres, statute miles and nautical miles. Inspect airport facts and aerial imagery, and start a comparison from an airport or completed measurement. [Ruler](docs/screens/route-distance.png) · [Inspection](docs/screens/route-inspection.png) |
| **Benchmarks** | Inspect labeled errors or random held-out pairs. The original benchmark includes 383 model disagreements. Its aggregate results remain separate from any selected example. [Benchmark](docs/screens/route-benchmark.png) |

The local browser review exercised selection and cancellation, stale replies, error handling, reduced motion, simulated WebGL loss, and blocked external requests. Desktop and phone emulation returned 5,540 km for JFK–LHR. Physical-phone performance and assistive-technology checks remain open. The local build log reported a large-bundle advisory.

## Research and reproducibility

**SEAL** uses double-radius labels and graph classification on the enclosing subgraph. **WalkPool** uses learned transition probabilities to characterize changes with the candidate edge present and absent. WalkPool §4.1 describes reusing SEAL’s train and test pairs for USAir. An early logistic-regression and random-forest proposal drew from studies with additional clustering and temporal methods. SEAL and WalkPool are the two paper implementations. The fitted logistic ensemble is an evaluation baseline. [SEAL paper](https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf) · [SEAL code](https://github.com/muhanzhang/SEAL) · [WalkPool paper](https://openreview.net/pdf/ad031c5e836c55357e2f13cdb18fa502a7eecc80.pdf) · [WalkPool code](https://github.com/DaDaCheng/WalkPooling)

| ROC AUC | SEAL | WalkPool |
| --- | ---: | ---: |
| Published USAir variants, 90% observed | 97.09 ± 0.70% | 98.68 ± 0.48% |
| Local USAir adaptations, ten shared splits | 97.04 ± 0.54% | 98.13 ± 0.44% |
| Worldwide held-out run, 7,610 balanced pairs | 0.9674 | 0.9813 |
| Matched worldwide subset, 216 pairs | 0.6583 | 0.8221 |
| Matched subset with offline airport-attribute inputs | 0.7561 | 0.8290 |

The worldwide preparation validates airport IDs and coordinates, merges reversed and repeated direct listings, and retains known carriers for the reveal. The 19,026 positive listings are split 60/20/20 for the reference graph, training partition and test. Training and test have sampled unlisted pairs. Validation comes from the training partition. Both models mask the candidate edge and use the same frozen reference graph. Refit predictions were checked against saved scores across the worldwide and ten USAir runs. The local adaptations use bounded neighborhoods and are documented alongside compute and model size. [Model details](docs/models.md) · [Course report](course/Route_Atlas_Report.pdf) · [Data snapshot](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets)

The supplemental evaluation includes five structural heuristics, a fitted five-input logistic ensemble, three training seeds on the fixed split, paired row-bootstrap intervals, calibration and WalkPool feature ablation. Hard pairs have a shared neighbor and are matched by endpoint degree and distance. Separate breakdowns cover distance and whether endpoints share a country. The U.S. label holdout removes every U.S.-incident pair from fitting and validation while retaining U.S. reference edges. Airport attributes add spherical coordinates and elevation to offline variants of both models. The live checkpoints use structure. Destination retrieval measures precision, recall and mean reciprocal rank across 48 origins. [Evaluation details and limitations](docs/evaluation.md) · [Paper scope](docs/paper-scope.md)

## Local startup and pending release

Use `npm run dev` to start Vite and the local Gradio/API stack. Use `npm run dev -- --offline` to skip external satellite requests. The packaged app starts with `python -m tools.serve`. The Gradio routes `/pairs`, `/compare` and `/reveal` serve catalog, scores and historical records. `/discover`, `/recover` and `/explain` support the expanded globe tools. Run IDs and pair checks guard against stale or mixed replies. [Setup](README.md) · [Learner’s guide](docs/LEARNERS_GUIDE.md) · [Learner’s guide PDF](course/Route_Atlas_Learners_Guide.pdf)

Hugging Face deployment awaits authorization and redistribution review. The prepared delivery consists of two model repositories, a Gradio API Space and a Static Space for the globe. Check the public artifacts and test both predictions and the separate record reveal in a signed-out browser after deployment. Keep the course bundle and private GitHub repository private. [Deployment guide](docs/deployment.md)
