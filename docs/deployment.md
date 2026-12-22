# Deploy Route Atlas to Hugging Face

**Release status, 22 December 2026.** The local bundles are ready for testing. Public deployment is deferred. For a local session, run `npm run dev` without a Hub token. See [chapter 23 of the guide](LEARNERS_GUIDE.md#follow-a-request-through-the-app) for the six requests the frontend needs.

**Check hosting eligibility first.** A Static Space can host the compiled globe for free. Model repositories store files. A running Python service is still required to build graphs and calculate predictions. Hugging Face lists CPU Basic at zero hourly cost but requires a paid plan to create a regular Gradio or Docker Space. A 402 at repository creation can therefore occur with a valid token. See the [Spaces overview](https://huggingface.co/docs/hub/spaces-overview).

The [ZeroGPU exception](https://huggingface.co/docs/hub/spaces-zerogpu) allows up to two ZeroGPU Gradio Spaces for eligible free personal accounts with verified email and an account older than 30 days. That path needs separate adaptation and testing. The instructions below target the staged CPU service.

Keep the private GitHub repository and classroom ZIP private. Both contain course materials and student IDs. Publish only the four directories below. The public API Space includes the derived airport graph and historical lookup. Review [redistribution terms](#review-redistribution-terms) before public upload. Keep tokens out of the frontend.

## 1. Sign in and build locally

Run from the project root after [first setup](../README.md#first-setup). Use a [Hugging Face write token](https://huggingface.co/settings/tokens) at the login prompt. Replace the example username with your actual Hugging Face username.

```sh
source .venv/bin/activate
hf auth login
hf auth whoami
HF_USER=your_hugging_face_username
npm run build:hf -- "$HF_USER"
```

The build prepares `web/dist` for the API Space `$HF_USER/route-atlas-api`. Nothing is uploaded yet. The local app keeps its local API.

## 2. Publish both model repositories

These steps create public resources. If a name is taken, inspect that repository before updating it. For subsequent updates to your own deployment, repeat the corresponding upload command.

```sh
hf repos create "$HF_USER/route-atlas-seal" --public &&
hf upload "$HF_USER/route-atlas-seal" artifacts/release/seal .
hf repos create "$HF_USER/route-atlas-walkpool" --public &&
hf upload "$HF_USER/route-atlas-walkpool" artifacts/release/walkpool .
```

Each model repository includes its checkpoint and card. The bundled Gradio Space uses local copies of both verified checkpoints so it can start without a token. An optional setup below pins the files to exact Hub commits.

## 3. Publish and test the Gradio API

```sh
hf repos create "$HF_USER/route-atlas-api" --repo-type space --sdk gradio --public &&
hf upload "$HF_USER/route-atlas-api" artifacts/release/space . --repo-type space
```

Wait for Running on the Space page. Check build logs if it fails. Test all six calls against the bundled worldwide run. To check the local app instead, replace `"$HF_USER"` on the first line with `http://127.0.0.1:8000/space`.

```sh
python - "$HF_USER" <<'PY'
import sys
from gradio_client import Client
target = sys.argv[1]
client = Client(target if target.startswith("http") else target + "/route-atlas-api")
catalog = client.predict(api_name="/pairs")
ids = {a["code"]: a["id"] for a in catalog["airports"]}
pair = (ids["KHI"], ids["MCT"])
scores = client.predict(*pair, api_name="/compare")
explanation = client.predict(*pair, api_name="/explain")
record = client.predict(*pair, api_name="/reveal")
ranking = client.predict(pair[0], api_name="/discover")
recovery = client.predict(pair[0], api_name="/recover")
for result in (scores, explanation, record, ranking, recovery):
    assert result["run_id"] == catalog["run_id"]
assert set(scores["models"]) == {"seal", "walkpool"}
assert record["listed"] is True and explanation["edges"]
assert ranking["candidates"] == 3256 and recovery["hidden"] == 12
assert sum(recovery["models"]["walkpool"]["listed"][:10]) == 5
print(scores["models"], record["carriers"])
PY
```

## 4. Publish the Three.js frontend

```sh
hf repos create "$HF_USER/route-atlas" --repo-type space --sdk static --public &&
hf upload "$HF_USER/route-atlas" web/dist . --repo-type space
```

Open `https://huggingface.co/spaces/YOUR_USERNAME/route-atlas` in a signed-out window. Use Predict on JFK and LHR, check both scores and reveal the listing. Save this URL, the API Space URL ending in `/route-atlas-api`, and both model URLs under `https://huggingface.co/YOUR_USERNAME/`. The GitHub repository stays private. Grant your instructor access separately if needed.

See the [Hub CLI](https://huggingface.co/docs/huggingface_hub/en/guides/cli), [Gradio Spaces](https://huggingface.co/docs/hub/spaces-sdks-gradio) and [Static HTML Spaces](https://huggingface.co/docs/hub/spaces-sdks-static) documentation.

## Optional local release staging

Begin with the prepared worldwide dataset and the paired model run. From the project
root, train the worldwide models and export the catalog and historical records when
these artifacts need to be regenerated.

```sh
python -m src.train --dataset world
python -m src.export
```

The packaged tree already contains `artifacts/release`. Build a fresh copy for verification in a new directory.

```sh
mkdir -p .cache
stage=$(mktemp -d .cache/staging.XXXXXX)
python -m tools.stage_release --output-dir "$stage/release"
diff -qr artifacts/release "$stage/release"
```

An unchanged run should produce no differences. Both the launcher and `tools.serve` read `artifacts/release/space`. When intentionally switching runs, validate the new bundle, retain the old release as a backup and move the verified tree into `artifacts/release`. Regenerate the supplementary results, rebuild the frontend with `npm run build` and restart the service. The upload commands also use the canonical paths below.

| Directory | Contents |
| --- | --- |
| `artifacts/release/seal` | SEAL checkpoint, model card, loading code, pinned dependencies and run metadata |
| `artifacts/release/walkpool` | WalkPool checkpoint, model card, loading code, pinned dependencies and run metadata |
| `artifacts/release/space` | Gradio entry point, pinned runtime, app and model code, both checkpoints, catalog, metrics and historical records |

Staging loads the trained models against the serving reference graph, verifies the
measured pair set and its historical positives, and checks one saved score from each
class against each live model. The Space validates SHA-256 checksums and run identity
at startup before serving requests. Each model metadata file identifies its own
checkpoint, graph, dataset and measured run.

## Run the staged Space

Start the staged entry point in the project’s Python environment. Port 7862 keeps it
separate from the source app.

```sh
cd artifacts/release/space
GRADIO_SERVER_PORT=7862 python app.py
```

The Space configuration pins Python 3.11 and Gradio 6.34.0, and its dependencies pin
PyTorch 2.16.0, NumPy 2.4.6 and the Hugging Face Hub client. The Linux requirements
use the CPU build of PyTorch. [Hugging Face Spaces configuration](https://huggingface.co/docs/hub/spaces-config-reference), [PyTorch CPU wheels](https://download.pytorch.org/whl/cpu/torch/)

The existing project environment includes `gradio_client`. In a second terminal,
compare and reveal the first benchmark pair. To explore another route, use the integer IDs of any two distinct entries from the airports list. The pairs list defines the benchmark only.

```python
from gradio_client import Client

client = Client("http://127.0.0.1:7862")
catalog = client.predict(api_name="/pairs")
first, second = catalog["pairs"][0]
comparison = client.predict(first, second, api_name="/compare")
print(comparison["models"])
historical_record = client.predict(first, second, api_name="/reveal")
print(historical_record)
```

## Stage a Space with model repository references

When both model repositories exist and their exact commits are known, stage a new
Space directory referencing those revisions. The commits must contain the same weight
files as the verified local run.

```sh
python -m tools.stage_release --output-dir artifacts/release-pinned \
  --seal-hub OWNER/SEAL_REPO@SEAL_FULL_COMMIT_SHA \
  --walkpool-hub OWNER/WALKPOOL_REPO@WALKPOOL_FULL_COMMIT_SHA
```

Replace all placeholders with the actual Hub repository names and 40-character
commit hashes. The generator writes Space preload entries for the two repositories.
At startup, the Space retrieves both public checkpoint files at those exact commits
and validates their hashes against the local manifest. [Hugging Face model cards](https://huggingface.co/docs/hub/model-cards), [Hugging Face Space preloading](https://huggingface.co/docs/hub/spaces-config-reference#preload_from_hub)

## Review redistribution terms

The Space bundle contains an adapted catalog and reference graph in `catalog.json`
and the historical route lookup in `answers.json`. Review the Kaggle repackaging
terms and upstream database rights before public use. OpenFlights identifies its
databases as ODbL 1.0 and rights in their individual contents as DbCL 1.0. The ODbL
addresses attribution, share-alike and access to publicly used derivative databases
or the changes needed to reproduce them. OurAirports releases its airport and runway
data into the public domain. Document the applicable terms and provide access to
the adapted data or changes where required. [Kaggle snapshot](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets), [OpenFlights data and licensing](https://www.openflights.org/data), [ODbL terms](https://opendatacommons.org/licenses/odbl/1-0/), [OurAirports data terms](https://ourairports.com/data/)

The model repositories include checkpoint weights, visible node identifiers, code
and metrics. Confirm redistribution rights and choose applicable project licenses
before sharing them. Treat any published historical lookup as accessible independently
of the UI sequence.
