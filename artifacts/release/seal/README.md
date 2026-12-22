---
library_name: pytorch
tags:
- link-prediction
- graph-neural-network
- aviation
---

# Route Atlas SEAL

Zhang and Chen’s SEAL learns from double-radius node labels in local enclosing subgraphs. This version uses spatial graph convolutions and DGCNN SortPooling. [Original paper](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf)

This CPU checkpoint classifies a possible historical nonstop connection between two
airports. Both endpoints and up to 22 adjacent airports
form the shared model input. The graph excludes the candidate edge before features are
computed. The score threshold is 0.50.

## Training and prediction

This is a compact implementation trained from scratch on an undirected OpenFlights
network. The worldwide protocol partitions historical links into a fixed reference
graph, training listings and test listings. The labeled partitions also contain
sampled unlisted pairs. Validation ROC-AUC selects the checkpoint during AdamW
training. The objective is binary cross-entropy on logits.

Live features describe graph structure. Coordinates, passenger demand, runway data
and airline names do not enter this checkpoint. Ranking eligible destinations reuses
these same scores. Removing one local edge and rescoring measures sensitivity to that
change, which cannot establish an airline’s reasons for operating a route.

## Held-out evaluation

Run `28beba1ffd1eaeea` contains 7,610 held-out pairs,
including 3,805 recorded routes. This model achieved ROC AUC
0.9674, average precision 0.9703
and F1 0.9120. Full model metrics, settings and artifact hashes are
in `model.json`.

The balanced samples support comparison across the two models. The score estimates
link membership under that sampling design and should be used for historical analysis.
Random unlisted pairs can be easier than plausible regional alternatives. Routes outside
this reference snapshot and current airline service require other evidence.

## Reuse

Prepare the matching worldwide `data/world.json` in Route Atlas with
`python -m src.prepare --download`. The dataset and graph hashes in this card's metadata
identify the precise input. Run this example from the model repository directory with
Python 3.11. The included `models.py` provides the graph extractor and architecture.

```sh
python -m pip install -r requirements.txt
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
```

## Source data and redistribution

The historical airport, airline and zero-stop route records come from the
[OpenFlights snapshot packaged on Kaggle](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets).
OpenFlights identifies its databases as [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
and individual contents as [DbCL 1.0](https://opendatacommons.org/licenses/dbcl/1-0/).
Its route feed stopped updating in June 2014. [OpenFlights data and licensing](https://www.openflights.org/data#license)

This repository contains code, weights, the checkpoint's node identifiers and measured
metadata. Review the upstream data terms and acknowledge the source if redistributing
data or publishing a result. Confirm rights and select a license for the project code
and weights before sharing this bundle.
