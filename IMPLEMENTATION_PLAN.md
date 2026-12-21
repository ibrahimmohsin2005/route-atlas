# Route Atlas · Design review and implementation plan

**Approved visual direction** · Center the entire interactive Three.js Earth around one question. *Was a nonstop connection between these two airports listed in the historical dataset?* Keep the answer hidden until the viewer has seen both predictions. Count a listing in either direction. The dataset cannot establish current service.

## Private repository and offline startup · 21 December 2026

Run `npm run dev` at the project root for the complete Vite and local Gradio stack. Use `npm run dev -- --offline` to skip satellite requests. Regional views use local NASA imagery. Browser checks blocked external requests and verified local prediction, measurement, history, benchmarks and airport inspection. The [deployment guide](docs/deployment.md) covers separate Hugging Face uploads. GitHub remains private and no public deployment is implied.

## Unrestricted globe prediction · 21 December 2026

**Implemented and verified locally.** Predict is the primary globe control. [Choose two airports](docs/screens/route-predict.png) by clicking, tapping or searching. The second choice runs SEAL and WalkPool and [draws both scores](docs/screens/route-predicted.png). The aerial view and a completed measurement also offer prediction shortcuts. Escape cancels selection.

The Three.js and Gradio clients accept all 5,387,403 distinct unordered pairs. The comparison API checks airport IDs and masks the target link. The separate reveal endpoint checks the full 19,026 historical listings. Exploratory pairs may have appeared in training. The published figures in the report still use the original 7,610 held-out pairs. This replaces the earlier restriction on selectable inputs.

Sol workers implemented the service expansion, globe picking and browser coverage. The lead reviewed the changes, integrated the prediction flow and checked the local builds. The tests cover the former JFK–LHR rejection, Karachi–Dubai, duplicate picks, both shortcuts, cancellation, held-out results and touch emulation. Deployment remains deferred.

## Airport discovery and distance · 21 December 2026

Sol workers implemented cursor picking, the great-circle overlay and the expanded airport catalog. The lead integrated the controls, reviewed the code and verified the packaged site.

- [Discovery](docs/screens/route-hover.png) projects the front hemisphere after each rotation. A small pool of markers and a nearest-airport label follow the pointer. A click opens satellite inspection. Drag and multitouch gestures suppress the click.
- [Measure](docs/screens/route-distance.png) supports any two of the 3,283 catalog airports. Search, map selection and the airport detail shortcut feed the same ruler. The distance is a great-circle estimate in kilometres, statute miles or nautical miles. The previous comparison remains available on exit.
- The dock now groups the city and airport code, both model scores and verdicts, a separate primary action and shuffle. The 7,610-pair model evaluation and history lookup retain their original restrictions.
- Desktop checks covered direct selection, unit conversion, editing, rotation and return to comparison. Touch emulation at 320 and 390 pixels reproduced the desktop JFK–LHR result of 5,540 km. A physical phone remains untested.

## Local release review · 20 December 2026

The project owner requested local packages only. [Start the packaged app](README.md) with `python -m tools.serve` in the project environment. [Desktop](docs/screens/route-desktop.png) · [Phone](docs/screens/route-mobile.png) · [Airport inspection](docs/screens/route-inspection.png) · [Model disagreement](docs/screens/route-disagreement.png)

**Five workstreams reviewed locally.** The original specifications and schedule below are the design baseline. This review records the delivered scope and differences.

- The globe opens on a valid ORD–LHR comparison. The camera uses a three-dimensional great circle for each route. SVG paths and HTML labels track the WebGL globe. Short and edge cases use separate leaders. The airport view adds EOX aerial tiles, OurAirports facts, zoom and retry.
- Benchmarks links to a labeled disagreement or a random test pair. The dialog closes for inspection. The reveal keeps per-pair truth separate. The prepared catalog has 383 disagreements. The full test contains 7,610 pairs drawn from 3,144 distinct endpoints.
- Run `28beba1ffd1eaeea` achieved 0.9674 and 0.9813 ROC-AUC worldwide. Refit predictions matched across all eleven files. Measurements, adaptation limits and operational caveats are in the [report](course/Route_Atlas_Report.pdf). [Notebook](notebooks/Route_Atlas.ipynb) · [Slides](course/Route_Atlas_Slides.pptx) · [Recording](course/Route_Atlas_Demo.mp4)
- The local service uses the staged Space artifacts. Tests exercised the Gradio JavaScript client, FastAPI errors, stale response handling, reduced motion, simulated WebGL loss and desktop and narrow viewports. The 1.19 MB minified main bundle still triggers Vite’s size advisory. Phone frame rate and assistive technology require hardware checks.
- Public Hub, Space, source repository and website URLs are deferred by request. Instructor approval, actual class duration and submission remain unconfirmed. No public artifacts have been created.

## Implementation workflow

Astra coordinates the work, owns the interfaces, integrates changes and reviews each task. Sol, Luna or Terra workers implement bounded tasks in the shared workspace. A worker handoff starts review. The lead reads the changes, runs focused checks, requests or makes corrections and records the result before accepting the task. The project owner has authorized local implementation. Instructor approval and publication are separate from that authorization.

| Task | Owner | Review criteria | Status |
| --- | --- | --- | --- |
| Globe and geographic overlays | Sol | Compare desktop and phone renders to the approved images. Check geographic alignment, zoom, drag, labels and route geometry. | Accepted locally · geometry and browser review |
| Frontend controls and API client | Sol | Exercise selection, errors, stale responses, benchmark display and reveal with live local predictions. | Accepted locally · both API transports |
| SEAL and WalkPool | Sol | Inspect the implementations against both papers. Check masks, splits, metrics, saved weights and CPU inference. | Accepted locally · paired refits verified |
| Dataset and service | Lead integration with workers | Verify provenance, identical test IDs, reference graph isolation and separate reveal. | Accepted locally · masks and disclosure verified |
| Release and course materials | Workers with lead review | Reproduce the build, test public links when published and check each artifact against the brief. | Local materials complete · publication deferred |

[Desktop concept](design/route-atlas-globe.png) · [Mobile concept](design/route-atlas-globe-mobile.png) · [Generation prompts](design/globe-prompts.md)

These images illustrate the comparison state. JFK–LHR and all scores in it are examples. The final product will use an eligible pair, measured values and dataset coordinates. The plan follows Student_Project_Assignment.pdf, pages 1–3. The written brief requires instructor approval of both papers before proceeding and specifies a 10-minute presentation. The earlier checklist mentions a waiver and a five-minute class slot. Confirm any changes with the instructor. The suggested four weeks carry no calendar deadline.

## 1 · What I would change

| Keep from the design | Improve before building | Acceptance check |
| --- | --- | --- |
| The separate record reveal | Begin with a single faint guide. Draw the two predictions together on receipt of a valid response. | Viewers can tell which stage they are in without reading instructions. |
| Two heights and line styles | Use solid mint and dashed apricot as permanent model identities. Put scores on the arcs and both verdicts in the bottom bar. | Both models remain distinguishable in grayscale and when they agree. |
| Airport search and random pair | Show selectable partners on the globe after the first choice. Search by city, code or name. Explain the restriction as “Only pairs reserved for testing are available.” | Selecting a marker or search result produces the same pair. No dead-end selections. |
| The frozen reference graph | Add a “Shared airports” layer after comparison. Show up to three actual common neighbors with faint spokes and the total count. Use a deterministic order, with a clear empty state. | Every spoke exists in the reference graph. This is network context, never a claim about what caused a score. |
| The benchmark table | Lead with one sentence based on measured ROC-AUC and latency. Let the viewer inspect errors and open a pair from the test set. | The full benchmark stays visible when inspecting a single example. An example chosen from errors is marked as such. |
| The notebook and API split | After approval, test model feasibility alongside globe design. Use the same response schema in development and deployment. | A clean production build contains no sample scores, fake results or answer lookup. |

**Visual grading.** The Three.js scene and API integration carry 20 points. Put both live verdicts on the globe and show measured metrics and method differences on the page. Animated arcs and 3D labels target the separate bonus of up to five points. VR is optional. The presenter chooses the routes.

## 2 · The screen and the motion

**Desktop.** Center the entire globe against near-black space. Aim for 80–86% of screen height with clear space around the atmosphere. Keep the top center empty. Place the airport picker, verdicts, action and shuffle in a slim bar below Earth. Use mint #91F8D3 for SEAL and apricot #FFB575 for WalkPool. Check both arc labels at 1366 × 768.

| State | Visible action | Behavior |
| --- | --- | --- |
| Choose | Two editable codes with city names, a neutral line, “Compare models” and “Shuffle pair” | Start with one eligible pair. Rotate the full globe to frame the pair over 750 ms. Drag interrupts immediately. |
| Pending | Two empty model columns and “Comparing…” | Keep rotation, zoom and new selections available. At 10 s explain possible Space startup. At 45 s offer Retry. Never simulate a percentage. |
| Compare | Both arcs draw from their common endpoints over 850 ms. Labels settle in about 150 ms. | Each arc shows the name and score. Show the verdict in the bar. Hover, focus or tap for latency. A 0.50 threshold applies to full precision. Mark scores near the boundary with enough decimals to avoid rounding contradictions. |
| Reveal | The action changes to a compact historical record in place. Both model columns retain their scores and gain “Correct” or “Incorrect”. | For a listing, show any known carriers. Otherwise say “No nonstop listing in this snapshot.” Preserve camera position. A reveal failure keeps the scores and allows a separate retry. |
| Explore | Switch on shared airports, inspect the benchmark or select another pair. | Any pair change clears scores, spokes, record and pending work. Return to the neutral guide. |

**Globe.** Use React, Vite, TypeScript and Three.js through React Three Fiber for direct control of shaders, line rendering and camera framing. A simple sphere with licensed, locally served day and night textures, a soft light boundary, a thin atmosphere and subtle clouds gives the globe depth. Align coordinates to the textures using known coastlines. Keep a dark ocean beneath high-contrast lines. Record texture sources and attribution. The generated image is a reference for art direction only.

**Geometry.** Convert latitudes and longitudes to unit vectors. Sample the shorter great-circle path and lift each line smoothly from zero at both ends. Keep heights independent of scores. Angle the camera slightly away from a head-on midpoint view so the two arcs separate in projection. Fit both endpoints, both arc crests and a label margin above the bottom bar. Test coincident coordinates, near-antipodes and date-line crossings. Use a stable fallback axis for ambiguous paths. For short pairs use offset labels with leaders. Zoom only on user input. Hide labels behind the planet and keep the equivalent text accessible. Recenter restores the whole globe.

**Mobile and reduced motion.** Fit the whole globe in up to 96% of the width. Leave space below it for a compact three-row panel. Avoid trapping page scroll. Test at 390 × 844 and 320 px width. Respect reduced motion with instant camera and draw transitions. Keep all actions keyboard accessible. Present a static map or coordinate summary and working comparison controls if WebGL fails.

**Performance targets to measure.** Aim for 60 fps on a laptop and at least 30 fps on a midrange phone. Cap pixel ratio, load a smaller texture first, reduce cloud detail before sacrificing text and stop redraws while idle. Separate time to usable globe, network wait, feature construction and model inference in tests.

## 3 · Paper and model decision

**Recommendation.** Propose SEAL and WalkPool for instructor approval. Both predict missing links and publish code. WalkPool §4.1 explicitly reuses SEAL’s positive and negative train and test sets for USAir. This supports a direct comparison. Ask to apply both methods to the worldwide [airport dataset](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets) in a separate experiment.

| Approach | How it reads the network | Main cost and evidence |
| --- | --- | --- |
| [SEAL, Zhang and Chen, NeurIPS 2018](https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf#page=7) · [author code](https://github.com/muhanzhang/SEAL) | Extract the neighborhood around both airports, label nodes by their position relative to the pair and learn patterns in that small graph. | Subgraph extraction per pair. Check high-degree hubs. Preserve structural labels and subgraph classification. |
| [WalkPool, Pan, Shi and Dokmanić, ICLR 2022](https://openreview.net/pdf?id=CCu6RcUMwK0) · [author code](https://github.com/DaDaCheng/WalkPooling) | Learn how walks through the local network change when the candidate edge is hypothetically added or removed. | Walk computations and memory for large neighborhoods. Construct both hypothetical cases identically for every example, independent of truth. |
| Original option · Logistic Regression and Random Forest | The [first study](https://ial.eecs.ucf.edu/pdf/Sukthankar-Xi-ASONAM2013.pdf#page=2) tests both classifiers. The [second](https://sites.icmc.usp.br/junio/PublishedPapers/Gimenes_et_al_IEEE-PerCom-SCI2014.pdf#page=1) studies temporal co-authorship. | The draft drops clustering, reweighting and activity filters. Task 3 asks for a model from each paper. Use these simplified baselines only with explicit instructor agreement. |

**Published evidence.** On USAir with 90% of links observed, [SEAL Table 2](https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf#page=8) reports AUC 97.09 ± 0.70% with latent features. [WalkPool Table 2](https://openreview.net/pdf?id=CCu6RcUMwK0#page=9) reports 98.68 ± 0.48% with distance labels. These are published figures. See the local release review above for the measured results.

**After approval.** Check licenses and dependencies. Train and reload both on a small development subset with a hub pair and an isolated airport. Time 100 warm CPU requests. Aim for both models together to finish within two seconds at the 95th percentile. Check memory use on the target host. If necessary, bound the common input neighborhood equally and disclose the change.

**Report.** Compare motivation, venue, architecture, data, metrics, results, cost, size, strengths and limitations. Check appendices for resource data. Mark missing figures as unreported. Explain differences due to splits, model variants and datasets. Cite all adaptations.

## 4 · Reproducible experiment

1. **Benchmark.** Run both methods on the same USAir pairs. Use the published 90/10 protocol and balanced negatives. Verify original split files if available. Otherwise use ten shared seeded splits and describe the runs as a new evaluation. Exclude test edges and mask each target before computing structural inputs. Report mean ROC-AUC and standard deviation.
2. **Prepare the globe dataset.** Pin the worldwide snapshot, inspect [field definitions](https://openflights.org/data.php) and log exclusions. Resolve unique airport IDs, validate coordinates and remove self-links. Merge reversed and duplicate zero-stop listings, preserving carriers separately.
3. **Freeze the worldwide split.** Use seed 42 to assign 60% of unique positives to the fixed reference graph, 20% to fitting and 20% to final test. Keep all eligible airports as nodes. Draw distinct unlisted pairs from the same airport universe, excluding all recorded positives. Balance fit and test separately. Reserve validation inside fit. Neither model may use fit or test edges in its reference graph.
4. **Train.** Use the same cleaned graph, pair IDs, labels, raw node information and preprocessing for both models. Keep each published method’s own representation and decoder. Fit transforms on training rows only. Use validation for tuning. Record source commits, changes and seeds.
5. **Evaluate.** Lock the settings and score the identical test rows once. Save true labels and both scores by pair ID. Use ROC-AUC for comparison with the papers. Include average precision, F1, precision, recall, accuracy, confusion matrices and an always-listed baseline. Balanced sampling makes these scores unsuitable as real-world flight probabilities.
6. **Check difficulty.** Random unlisted pairs may be unusually easy. Predefine a secondary view within 1,500 km where each airport has at least one visible neighbor. Report counts, false positives and any sparse groups. Show the full test result first. Separate isolated-airport errors and inspect disagreements without tuning on them.
7. **Measure cost.** Time 100 identical single pairs after 10 warmups on one CPU. Report median and p95 for model-only and total server processing separately. Record hardware, package versions, training time, model file sizes, shared graph size and run ID. Export the split, metrics, predictions, fitted artifacts, feature schema and airport catalog together.

## 5 · Integration and release

| Gradio operation | Contract and failure handling |
| --- | --- |
| `/pairs` | Return run ID, snapshot information, airports, eligible pair IDs and aggregate metrics. Exclude per-pair truth. Shuffle pair order independently of class. |
| `/compare` | Validate IDs and membership. Return both model names, labels, scores, timings, canonical pair, run ID and optional shared neighbors from the reference graph. Reject partial or inconsistent replies. |
| `/reveal` | A separate lookup returns the canonical pair, run ID, recorded label and known carriers. The client calculates correctness. A public API allows deliberate lookups, so the separation protects the audience sequence and inference integrity. |

**Consistency.** Invalidate old requests with a monotonically increasing selection ID, even for A → B → A changes. Confirm pair and run ID before every display update. Refuse comparisons if the loaded models, graph and benchmark versions differ. Test waking, timeout, offline, retry, repeated requests, invalid pairs and failed reveals.

**Repository.** Use notebooks/ for the reproducible run, src/ for shared data and inference logic, tests/ for fixtures, space/ for Gradio and web/ for the Three.js client. Pin environments and create a README with setup, training, evaluation, startup, attribution and live links. Keep publishing tokens outside the client, notebook and repository. Scan tracked files, history, notebook outputs and build files before release.

## 6 · Build order and evidence

The brief suggests four weeks. Research, evaluation, hosting and the Three.js integration each carry 20 points. Documentation and presentation carry 10 each. No calendar deadline is given.

| Phase | Work | Exit evidence |
| --- | --- | --- |
| Week 1 · Papers | Request approval for both papers and the worldwide extension. Start the comparison once approved. | Record approval, paper citations, public code and intended adaptations. |
| Week 2 · Data and interaction | Profile both models. Lock both splits and the API schema. Test globe controls on short, long and date-line routes. | Zero overlap including reversed pairs. Swapping airports preserves features. The toy triangle test removes the target in both directions and retains the common neighbor. |
| Week 2 · Evaluation | Complete training and evaluation, then populate the results view from exported metrics. | Reloaded scores match, predictions align by pair and the same run ID appears in the app and report. |
| Week 3 · Hosting | Prepare two Hub model cards and artifacts, one Gradio Space and the Vite deployment. Exercise the real site signed out. | One listed and one unlisted pair verified against responses. No stale results under input changes. Screen reader, motion, zoom and recovery checks pass. |
| Week 4 · Integration | Connect the globe to the live API. Check a clean clone, public links and the final hand-ins. | Cite every paper, library, dataset, model and code source. Each team member can explain the entire project. |

**Six submissions from the original brief, page 2**

- A 6–10 page PDF with introduction, both paper summaries, comparison table, experimental setup, results, discussion, conclusion and references.
- Training and evaluation notebook or GitHub repository with settings and paired predictions.
- Two Hugging Face model URLs with cards and one working Space URL.
- Three.js GitHub repository with README and live website URL.
- A 2–3 minute MP4 or video link showing the live comparison, reveal and findings.
- Slides for the specified 10-minute presentation. Keep a five-minute cut if the class slot is shorter.
