# Route Atlas

**Ibrahim Mohsin · 24108162**  /  **Talha Zubair · 24108188**

Can a network of known routes reveal a missing connection? Choose **Predict** and click two airports to compare SEAL and WalkPool. **Discover** ranks destinations from one airport. **Explain** measures how the scores change when a nearby link is hidden. Reveal the historical records to check the predictions.

**Learn the project** · [33-page PDF](course/Route_Atlas_Learners_Guide.pdf) · [Offline HTML to download](course/Route_Atlas_Learners_Guide.html) · [Read on GitHub](docs/LEARNERS_GUIDE.md) · [Run the notebook](notebooks/Route_Atlas.ipynb)

Start with Karachi–Muscat in chapter 1. Draw the four-airport example in chapter 6 and use it to work through SEAL and WalkPool in chapters 7–10. Chapters 11–22 cover training and evaluation. Chapters 23–28 trace the app and include two Python labs. Chapters 29–31 include presentation practice, exercises, answers and references.

![Route Atlas showing measured predictions over the North Atlantic](docs/screens/route-desktop.png)

## Run Route Atlas

From the project root on the configured Mac, start the entire app with one command.

```sh
npm run dev
```

Open [Route Atlas](http://127.0.0.1:8000/) or [Gradio](http://127.0.0.1:8000/space/). The launcher starts Vite on port 8000 and the Python inference service on port 7860, both on loopback. Control-C stops both. No Hugging Face login is required.

Use `npm run dev -- --offline` to skip satellite downloads altogether. The globe, both models, search, measurement, historical records, benchmarks and airport facts work offline after setup. The [regional airport view](docs/screens/route-offline.png) uses a local NASA texture. High-resolution satellite tiles require internet and send tile coordinates to EOX. If the browser detects no network or a request fails, the regional view takes over.

### First setup

A fresh clone or ZIP needs Node.js, Python 3.11 and a one-time dependency installation. Run these in a regular Terminal with internet access, then use the command above. The private repository includes prepared data, weights, a compiled client and the staged Space.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci --prefix web
```

The prebuilt version also works with just the Python environment. Run `.venv/bin/python -m tools.serve` on its own. Use `--port 8010` if needed. The [Hugging Face guide](docs/deployment.md) explains how to publish separate model, API and globe repositories.

Tested on Apple M5 with native ARM64 Python 3.11.15, PyTorch 2.16.0 and Chrome. In the restricted macOS agent sandbox, CPU capability queries returned permission errors during PyTorch initialization and Chrome could not register with macOS. The same builds ran in ordinary user processes. Use a regular Terminal session for any command that imports torch or launches Chrome.

## Discover and explain

- Choose **Discover** and click one airport or search for KHI. The globe draws the strongest missing connections. Switch between SEAL and WalkPool and move the slider to 5, 10 or 20.
- Select **Reveal records** to compare those rankings with the historical archive. For Karachi, WalkPool recovered 5 of 12 hidden listings among its top 10 from 3,256 candidates. Across 48 sampled origins, WalkPool averaged 12.7% precision and 40.1% recall at 10. The single-airport example is unusually strong.
- Select a destination row for a two-model comparison. **Explain** tests each neighboring link by removing it, rebuilding the local graph and scoring again. Hover or focus a row to highlight the link. A positive difference means hiding it lowered the score.
- Open **Benchmarks** for rankings, matched pairs, calibration, repeatability, structural baselines and ablations. [What the papers support](docs/paper-scope.md) distinguishes the published methods from the worldwide experiments. [Evaluation protocol](docs/evaluation.md) · [Results JSON](artifacts/evaluation.json) · [Discovery screenshot](docs/screens/route-discovery.png) · [Sensitivity screenshot](docs/screens/route-explain.png)

## Predict and explore

- Choose **Predict** and pick two different airports on the globe. You can also search for either endpoint by city, airport name or code. The second pick runs both models. Try JFK and LHR, then **Reveal record**. Press Escape to cancel selection and restore the previous route.
- Start with **Predict from** in an airport’s aerial view or select **Predict this route** after measuring a distance.
- All 3,283 catalog airports are available, giving 5,387,403 unordered pairs. **Held-out test** marks the original evaluation set. **Exploratory** marks all other pairs, including possible training examples. The app masks the chosen link in both directions before extracting model inputs. The original classification benchmark uses the 7,610 held-out pairs. Discovery has a separate retrieval evaluation.

- Move across the globe to light up nearby airports. Click the highlighted dot or tap an airport location to inspect it. Dragging rotates Earth. Zoom in to separate nearby airports.
- Choose **Measure** and select two airports on the globe, or search the A and B fields by code or name. You can also start from **Measure from** in an airport’s detail view. The ruler covers all 3,283 airports. Select km, mi or nmi to switch units, use the reset arrow to clear, and choose **Done** to return to your comparison.
- Distances follow the shorter great circle between the two airport coordinates on a sphere with mean radius 6,371.0088 km. They approximate surface distance. Actual flown routes can be longer.
- Open the airport codes in the comparison dock. Search by city, name or code and choose a different second airport, then click **Compare models**. Shuffle draws another held-out pair.
- Mint solid lines identify SEAL. Apricot dashes identify WalkPool. A score at least 0.50 predicts a listing. Hover or select a score for inference time. Arc height identifies the model.
- Select **Reveal record** for historical carriers when available. **Shared airports** shows up to three common neighbors and the full count. This is graph context, independent of the predicted explanation.
- **Benchmarks** offers a random pair or a labeled disagreement. Among 383 disagreements, WalkPool was correct on 248 and SEAL on 135.
- Drag, pinch or use the controls. With the globe focused, use the arrows, plus, minus and Home. Escape closes a dialog. The interface honors reduced motion and supports a static fallback.

[Pick airports](docs/screens/route-predict.png) · [Model results](docs/screens/route-predicted.png) · [Hover preview](docs/screens/route-hover.png) · [Distance preview](docs/screens/route-distance.png) · [Phone preview](docs/screens/route-measure-390.png)

## What was measured

Worldwide run `28beba1ffd1eaeea` uses a frozen network of 11,416 links across 3,283 airports. There are 3,144 endpoints available among 7,610 held-out pairs. Classes are balanced. These are compact CPU adaptations trained from scratch. They measure recovery of entries in a historical snapshot. Scores cannot establish current service or real-world probability.

| Metric | SEAL | WalkPool |
| --- | ---: | ---: |
| Worldwide ROC-AUC | 0.9674 | 0.9813 |
| ROC-AUC among 216 matched pairs | 0.6583 | 0.8221 |
| Mean precision@10 across 48 origins | 12.50% | 12.71% |
| Mean recall@10 across 48 origins | 30.71% | 40.14% |
| F1 | 0.9120 | 0.9277 |
| Accuracy | 91.52% | 93.01% |
| Median forward pass | 0.074 ms | 0.128 ms |
| p95 forward pass | 0.081 ms | 0.138 ms |
| Checkpoint bytes | 56,241 | 30,597 |
| USAir mean ROC-AUC ± sample SD, ten splits | 97.04 ± 0.54% | 98.13 ± 0.44% |

The timing study used 100 warm single-pair CPU requests after ten warmups. Both forward passes plus feature extraction took 0.278 ms at p95. Browser and network time are excluded. See [architecture](docs/models.md), [metrics](artifacts/world/metrics.json), [paired results](artifacts/world/predictions.json) and [USAir splits](artifacts/usair-summary.json).

## Reproduce and develop

The [training and evaluation notebook](notebooks/Route_Atlas.ipynb) needs a Python 3.11 Jupyter kernel with the project dependencies. Install ipykernel separately if needed. It opens the packaged results by default. Enable `REBUILD_DATA`, `REFIT` and `RERUN_EVALUATION` to repeat the experiments in a separate cache. Alternatively, use the CLI below in a fresh working copy. These commands replace working experiment files and leave the existing staged bundle untouched.

```sh
python -m src.prepare --download
python -m src.train --dataset all
python -m src.export
python -m src.evaluate
python -m pytest -q
```

Preparation reads existing raw inputs first and downloads missing files using curl. The [input digest list](docs/input-hashes.json) pins the Kaggle archive and original benchmark files. OurAirports metadata may change on fresh downloads and only affects the display. In a source checkout without artifacts, run the steps above, then `python -m tools.stage_release` once. [Release instructions](docs/deployment.md) cover restaging to a new directory and independent model loading.

For the optional FastAPI development transport, stop the root launcher first and run the following in two terminals. Use Node 26 and the lockfile in web/.

```sh
# Terminal 1, activated Python environment
python -m uvicorn space.api:app --host 127.0.0.1 --port 7860
```

```sh
# Terminal 2
cd web
npm ci
npm run dev -- --host 127.0.0.1
```

The development URL is [localhost port 5173](http://127.0.0.1:5173). Vite proxies /api to FastAPI. From web/, `npm run build:local` compiles the same-origin Gradio bundle used by tools.serve. The standard `npm run build` uses /api by default. Set `VITE_SPACE_ID` to a Gradio URL or a Hub Space ID at build time for a standalone Gradio frontend. Keep tokens out of Vite variables. Gradio exposes /pairs, /compare, /reveal, /discover, /recover and /explain. Discovery and recovery take a single origin ID (field a in FastAPI). Pair calls take any two distinct integer IDs from the airports list. The pairs list is the fixed benchmark. FastAPI accepts the same IDs as JSON fields a and b.

From the root, use `npm test` for geometry, networks and units. Run `node web/tests/network.mjs` against the running app to verify discovery, reveal, explanations and the supplementary benchmark. With the local package running, use `node web/tests/offline.mjs` to block external browser requests and verify offline inference and airport inspection. Use `node web/tests/predict.mjs` to test click and touch prediction, keyboard search, historical reveal, airport shortcuts and benchmark labels. Use `node web/tests/explore.mjs` to test airport discovery, inspection, search, distance conversions, drag suppression and touch emulation. With Chrome installed and the development servers running, run `node web/tests/recovery.mjs`. For the single-port package, run `APP_URL=http://127.0.0.1:8000 node web/tests/browser.mjs`. Screenshots go to the OS temporary directory unless SCREEN_DIR is set. Use `node web/tests/space.mjs` for reselection and reveal on the Gradio form. To rebuild the private ZIP from a complete working folder, run `python -m tools.package`.

## Course materials

[10-page report](course/Route_Atlas_Report.pdf) · [14 slides](course/Route_Atlas_Slides.pptx) · [Speaker guide](course/Presenter_Notes.md) · [2 min 40 s captioned recording](course/Route_Atlas_Demo.mp4) · [Implementation plan](IMPLEMENTATION_PLAN.md) · [Plan PDF](Route_Atlas_Plan.pdf) · [Paper proposal](Route_Atlas_Paper_Proposal.pdf)

The recording shows prediction, measurement, disagreement, discovery, sensitivity and the wider ranking results. Slides 1–11 form the ten-minute talk. Slides 12–14 provide references and extra results for questions.

Edit the [guide source](docs/LEARNERS_GUIDE.md) and run `python -m tools.learners` followed by `node web/print-guide.mjs` to regenerate the figures, standalone HTML and PDF. Printing uses Playwright with installed Chrome and checks the fit of every chapter. The HTML includes all images. Its links to project files require access to the private repository.

The report, slide and planning generators are `tools/report.py`, `tools/slides.py` and `tools/planning_docs.py`. They use macOS fonts, ReportLab 5.1.3, python-pptx 1.0.2 and Pillow. For a fresh recording, install Playwright’s video binary with `npx playwright install ffmpeg` inside web/, put FFmpeg on PATH, then run `APP_URL=http://127.0.0.1:8000 node web/tests/demo.mjs` from the root with the app running. These generators replace their corresponding output files.

**Private GitHub repository.** The [SEAL model](artifacts/release/seal), [WalkPool model](artifacts/release/walkpool) and [Gradio Space](artifacts/release/space) are staged directories. No public URL is claimed. Instructor approval remains unconfirmed. The private course archive includes student IDs, raw inputs and derived records. Keep it private and review attribution and redistribution requirements before any public release.

## Sources and credits

- M. Zhang and Y. Chen, [Link Prediction Based on Graph Neural Networks](https://proceedings.neurips.cc/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf), NeurIPS 2018. [Author code and USAir network](https://github.com/muhanzhang/SEAL/tree/ca1f019a15fb0c21796042165b4e6bee73981dd3).
- L. Pan, C. Shi and I. Dokmanić, [Neural Link Prediction with Walk Pooling](https://openreview.net/forum?id=CCu6RcUMwK0), ICLR 2022. [Author repository and original split files](https://github.com/DaDaCheng/WalkPooling/tree/df01cfc293e429d09ad51f83bc831f3ca9ff098c/data/splitted).
- [Kaggle worldwide snapshot](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets) from [OpenFlights](https://openflights.org/data.php), [OurAirports](https://ourairports.com/data/), [NASA texture credits](web/public/earth/ATTRIBUTION.md) and [EOX Sentinel-2 cloudless](https://cloudless.eox.at/) by EOX IT Services GmbH, modified Copernicus Sentinel data 2024, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- Scientific stack and serving use [PyTorch](https://pytorch.org/), [NumPy](https://numpy.org/), [SciPy](https://scipy.org/), [scikit-learn](https://scikit-learn.org/), [pandas](https://pandas.pydata.org/), [Jupyter](https://jupyter.org/), [Gradio and its clients](https://www.gradio.app/), [Hugging Face Hub](https://huggingface.co/docs/huggingface_hub/), [FastAPI](https://fastapi.tiangolo.com/), [Pydantic](https://docs.pydantic.dev/) and [Uvicorn](https://www.uvicorn.org/).
- Interface and tests use [React](https://react.dev/), [Three.js](https://threejs.org/), [React Three Fiber](https://r3f.docs.pmnd.rs/), [Lucide](https://lucide.dev/), [TypeScript](https://www.typescriptlang.org/), [Vite](https://vite.dev/), [Playwright](https://playwright.dev/) and [pytest](https://pytest.org/). The pins in [requirements.txt](requirements.txt) and [package-lock.json](web/package-lock.json) identify installed dependencies.
- Course production uses [ReportLab](https://www.reportlab.com/), [python-pptx](https://python-pptx.readthedocs.io/), [Pillow](https://python-pillow.org/), [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) and [FFmpeg](https://ffmpeg.org/). OpenAI Codex assisted with research, code, testing, documentation and presentation drafts. Image generation was used for early visual concepts. The finished globe renders NASA textures in WebGL.
