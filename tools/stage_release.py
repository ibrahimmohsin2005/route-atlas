"""Build local Hugging Face model and Space repositories from one verified run."""

import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory

from space.app import MODEL_LABELS, RELEASE_FILES
from space.service import load_service


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GRADIO_VERSION = "6.34.0"
PYTHON_VERSION = "3.11"
TORCH_REQUIREMENTS = """--extra-index-url https://download.pytorch.org/whl/cpu
torch==2.16.0+cpu; sys_platform == "linux"
torch==2.16.0; sys_platform != "linux"
numpy==2.4.6
"""
SPACE_REQUIREMENTS = TORCH_REQUIREMENTS + f"gradio=={GRADIO_VERSION}\nhuggingface-hub==2.8.0\n"
SOURCES = """The historical airport, airline and zero-stop route records come from the
[OpenFlights snapshot packaged on Kaggle](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets).
OpenFlights identifies its databases as [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
and individual contents as [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/).
Its route feed stopped updating in June 2014. [OpenFlights data and licensing](https://www.openflights.org/data#license)
"""
REUSE_MODEL = '''python -m pip install -r requirements.txt
python - /path/to/route-atlas/data/world.json <<'PY'
import hashlib
import json
import sys
from pathlib import Path
import torch
from models import FEATURE_VERSION, ReferenceGraph, make_model

meta = json.loads(Path("model.json").read_text())
data_bytes = Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(data_bytes).hexdigest() == meta["dataset_sha256"]
data = json.loads(data_bytes)
graph = ReferenceGraph(data["reference"], [a["id"] for a in data["airports"]], meta["max_nodes"])
weights = Path(meta["checkpoint"])
assert hashlib.sha256(weights.read_bytes()).hexdigest() == meta["checkpoint_sha256"]
checkpoint = torch.load(weights, map_location="cpu", weights_only=True)
assert checkpoint["run_id"] == meta["run_id"]
assert checkpoint["feature_version"] == meta["feature_version"] == FEATURE_VERSION
assert checkpoint["graph_digest"] == meta["graph_digest"] == graph.digest
model = make_model(meta["model"], graph.max_nodes)
model.load_state_dict(checkpoint["state_dict"])
model.eval()
first, second, _ = data["test"][0]
with torch.inference_mode():
    score = model(graph.subgraphs([(first, second)])).sigmoid().item()
print(first, second, score, score >= 0.5)
PY
'''
PAPERS = {
    "seal": (
        "Zhang and Chen’s SEAL learns from double-radius node labels in local enclosing "
        "subgraphs. This version uses spatial graph convolutions and DGCNN SortPooling.",
        "https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf",
    ),
    "walkpool": (
        "Pan, Shi and Dokmanić’s WalkPool learns attention-weighted transition probabilities. "
        "This version pools endpoint returns, cross-endpoint walks and trace changes after "
        "adding or removing the candidate edge.",
        "https://openreview.net/pdf?id=CCu6RcUMwK0",
    ),
}
SPACE_ENTRY_POINT = """from os import getenv
from pathlib import Path

from space.app import create_demo


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    demo = create_demo(root / "artifacts" / "world", manifest_path=root / "release.json")
    host = "0.0.0.0" if getenv("SPACE_ID") else "127.0.0.1"
    demo.launch(server_name=getenv("GRADIO_SERVER_NAME", host))
"""


def _text(path, content):
    path.write_text(content, encoding="utf-8")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path, payload):
    _text(path, json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n")


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _check_source(source):
    service, _ = load_service(source)
    # The serving tables can be inspected separately from the two model calls.
    metrics = _read_json(source / "metrics.json")
    predictions = _read_json(source / "predictions.json")
    answers = _read_json(source / "answers.json")["records"]
    by_pair = {(row["source"], row["target"]): row for row in predictions}
    if len(predictions) != len(by_pair) or set(by_pair) != service.pairs:
        raise ValueError("Prediction and catalog pairs differ")
    if {row["label"] for row in predictions} != {0, 1}:
        raise ValueError("Paired predictions must contain both binary classes")
    positive = {f"{first}-{second}" for (first, second), row in by_pair.items() if row["label"]}
    if set(answers) != positive or len(positive) != metrics["test_positives"]:
        raise ValueError("Historical records and measured labels differ")

    for name in MODEL_LABELS:
        if (source / f"{name}.pt").stat().st_size != metrics[name]["size_bytes"]:
            raise ValueError(f"The {name} checkpoint size differs from the measured artifact")
    for label in (0, 1):
        pair = next(pair for pair, row in by_pair.items() if row["label"] == label)
        outputs = service.compare(*pair)["models"]
        for name in MODEL_LABELS:
            if not isclose(outputs[name]["score"], by_pair[pair][name], rel_tol=0, abs_tol=1e-5):
                raise ValueError(f"The {name} checkpoint does not reproduce measured scores")
    return metrics


def _model_card(name, metrics):
    label = MODEL_LABELS[name]
    summary, reference = PAPERS[name]
    model_metrics = metrics[name]
    return f"""---
library_name: pytorch
tags:
- link-prediction
- graph-neural-network
- aviation
---

# Route Atlas {label}

{summary} [Original paper]({reference})

This CPU checkpoint classifies a possible historical nonstop connection between two
airports. Both endpoints and up to {metrics['settings']['max_nodes'] - 2} adjacent airports
form the shared model input. The graph excludes the candidate edge before features are
computed. The score threshold is {metrics['threshold']:.2f}.

## Training and prediction

This is a compact implementation trained from scratch on an undirected OpenFlights
network. The worldwide protocol partitions historical links into a fixed reference
graph, training listings and test listings. The labeled partitions also contain
sampled unlisted pairs. Validation ROC-AUC selects the checkpoint during AdamW
training. The objective is {"binary cross-entropy on logits" if name == "seal" else "mean squared error on sigmoid scores"}.

Live features describe graph structure. Coordinates, passenger demand, runway data
and airline names do not enter this checkpoint. Ranking eligible destinations reuses
these same scores. Removing one local edge and rescoring measures sensitivity to that
change, which cannot establish an airline’s reasons for operating a route.

## Held-out evaluation

Run `{metrics['run_id']}` contains {metrics['test_count']:,} held-out pairs,
including {metrics['test_positives']:,} recorded routes. This model achieved ROC AUC
{model_metrics['roc_auc']:.4f}, average precision {model_metrics['average_precision']:.4f}
and F1 {model_metrics['f1']:.4f}. Full model metrics, settings and artifact hashes are
in `model.json`.

The balanced samples support comparison across the two models. The score estimates
link membership under that sampling design and should be used for historical analysis.
Random unlisted pairs can be easier than plausible regional alternatives. Routes outside
this reference snapshot and current airline service require other evidence.

## Reuse

Prepare the matching worldwide `data/world.json` in Route Atlas with
`python -m src.prepare --download`. The dataset and graph hashes in this card's metadata
identify the precise input. Run this example from the model repository directory with
Python {PYTHON_VERSION}. The included `models.py` provides the graph extractor and architecture.

```sh
{REUSE_MODEL.rstrip()}
```

## Source data and redistribution

{SOURCES}
This repository contains code, weights, the checkpoint's node identifiers and measured
metadata. Review the upstream data terms and acknowledge the source if redistributing
data or publishing a result. Confirm rights and select a license for the project code
and weights before sharing this bundle.
"""


def _stage_model(base, name, source, metrics, hashes):
    base.mkdir()
    checkpoint = f"{name}.pt"
    copyfile(source / checkpoint, base / checkpoint)
    copyfile(PROJECT_ROOT / "src" / "models.py", base / "models.py")
    _text(base / "requirements.txt", TORCH_REQUIREMENTS)
    _text(base / "README.md", _model_card(name, metrics))
    _write_json(base / "model.json", {
        "model": name,
        "architecture": MODEL_LABELS[name],
        "checkpoint": checkpoint,
        "checkpoint_sha256": hashes[checkpoint],
        "dataset_sha256": metrics["data_digest"],
        "graph_digest": metrics["graph_digest"],
        "run_id": metrics["run_id"],
        "feature_version": metrics["feature_version"],
        "max_nodes": metrics["settings"]["max_nodes"],
        "threshold": metrics["threshold"],
        "test_count": metrics["test_count"],
        "test_positives": metrics["test_positives"],
        "training_settings": metrics["settings"],
        "environment": metrics["environment"],
        "metrics": metrics[name],
    })


def _space_readme(run_id, pins):
    models = ""
    source = "The staged Space ships with both verified model checkpoints."
    if pins:
        repos = "".join(f"\n- {pin['repo_id']}" for pin in pins.values())
        preloads = "".join(
            f"\n- {pin['repo_id']} {name}.pt {pin['revision']}" for name, pin in pins.items()
        )
        models = f"models:{repos}\npreload_from_hub:{preloads}\n"
        source = "The Space retrieves both verified checkpoints from the Hub at the commits in `release.json`."
    return f"""---
title: Route Atlas
emoji: 🌐
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: "{GRADIO_VERSION}"
python_version: "{PYTHON_VERSION}"
app_file: app.py
suggested_hardware: cpu-basic
{models}---

# Route Atlas

Compare SEAL and WalkPool on any two different catalog airports, then reveal whether a zero-stop
connection was recorded in the historical snapshot. Run `{run_id}` serves live CPU inference.
{source}

Use `python app.py` to launch locally with Python {PYTHON_VERSION} and the pinned requirements.
Use `/compare` and `/reveal` for a pair, and `/explain` for one-link removal sensitivity.
Call `/discover` for a single origin and `/recover` to check its rankings against the archive.
Use integer IDs from the
`airports` list in `/pairs`. Its separate `pairs` list defines the held-out benchmark.
Other predictions are exploratory and may involve training examples.

Discovery excludes the origin, its visible neighbors and all labeled training
pairs, including validation. The response ranks up to 20 candidates per model.
Recovery returns historical matches in rank order. An absent record can reflect
incomplete coverage. Both operations concern the original snapshot.

Explanation reports the original score minus the score after hiding one visible
edge and rebuilding the neighborhood. Positive values mean that hiding the edge
decreased the score. These diagnostics reuse the same two models as comparison.

## Data attribution

{SOURCES}
Airport names, coordinates and runway details may include public-domain
[OurAirports downloads](https://ourairports.com/data/). The historical route labels and
carrier listings remain from the OpenFlights snapshot.

This staged repository contains a derived airport catalog, a visible graph and historical
answer records. Review ODbL attribution, share-alike and source-access terms and check the
Kaggle repackaging terms before public use or redistribution. The records support historical
comparison only.
"""


def _stage_space(base, source, metrics, hashes, pins):
    artifact_dir = base / "artifacts" / "world"
    artifact_dir.mkdir(parents=True)
    for filename in RELEASE_FILES:
        if Path(filename).stem not in pins:
            copyfile(source / filename, artifact_dir / filename)
    for relative in ("space/__init__.py", "space/app.py", "space/service.py", "src/__init__.py", "src/models.py"):
        destination = base / relative
        destination.parent.mkdir(exist_ok=True)
        copyfile(PROJECT_ROOT / relative, destination)
    _text(base / "app.py", SPACE_ENTRY_POINT)
    _text(base / "requirements.txt", SPACE_REQUIREMENTS)
    _text(base / "README.md", _space_readme(metrics["run_id"], pins))
    _write_json(base / "release.json", {"run_id": metrics["run_id"], "sha256": hashes, "hub_models": pins})


def stage_release(source, output, pins=None):
    """Write three local repositories into a new output directory."""
    source, output = Path(source), Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Choose a new release directory. {output} already exists.")
    pins = pins or {}
    if pins and set(pins) != set(MODEL_LABELS):
        raise ValueError("Both Hub model revision pins are required")
    if pins and len({pin["repo_id"] for pin in pins.values()}) != len(MODEL_LABELS):
        raise ValueError("Use distinct Hub model repositories")
    for pin in pins.values():
        _hub_pin(f"{pin['repo_id']}@{pin['revision']}")

    metrics = _check_source(source)
    hashes = {filename: _digest(source / filename) for filename in RELEASE_FILES}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".route-atlas-", dir=output.parent) as temp:
        staging = Path(temp) / "release"
        staging.mkdir()
        for name in MODEL_LABELS:
            _stage_model(staging / name, name, source, metrics, hashes)
        _stage_space(staging / "space", source, metrics, hashes, pins)
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Release output was created during staging. {output} already exists.")
        staging.rename(output)
    return metrics["run_id"]


def _hub_pin(value):
    pattern = r"([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)@([0-9a-f]{40})"
    match = re.fullmatch(pattern, value)
    if match is None:
        raise argparse.ArgumentTypeError("expected OWNER/MODEL@FULL_COMMIT_SHA")
    repo_id, revision = match.groups()
    return {"repo_id": repo_id, "revision": revision}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", type=Path, default=PROJECT_ROOT / "artifacts" / "world")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "artifacts" / "release")
    parser.add_argument("--seal-hub", type=_hub_pin)
    parser.add_argument("--walkpool-hub", type=_hub_pin)
    args = parser.parse_args()
    if bool(args.seal_hub) != bool(args.walkpool_hub):
        parser.error("provide both --seal-hub and --walkpool-hub")
    pins = {"seal": args.seal_hub, "walkpool": args.walkpool_hub} if args.seal_hub else None
    run = stage_release(args.artifact_dir, args.output_dir, pins)
    print(f"Staged run {run} in {args.output_dir}")


if __name__ == "__main__":
    main()
