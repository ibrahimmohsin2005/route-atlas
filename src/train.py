"""Fit, evaluate and export the paired Route Atlas models."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from math import asin, cos, radians, sin, sqrt
import os
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import sklearn
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
import torch
from torch.nn import functional as F

from .models import (
    DEFAULT_MAX_NODES,
    FEATURE_VERSION,
    MODEL_NAMES,
    ReferenceGraph,
    Subgraphs,
    load_predictor,
    make_model,
)


def _read_split(path: Path):
    raw = path.read_bytes()
    data = json.loads(raw)
    reference = {tuple(sorted(pair)) for pair in data["reference"]}
    rows = {}
    for split in ("train", "test"):
        rows[split] = [(*sorted((first, second)), label) for first, second, label in data[split]]
        pairs = [(first, second) for first, second, _ in rows[split]]
        if len(set(pairs)) != len(pairs) or any(first == second for first, second in pairs):
            raise ValueError(f"{path.name} contains duplicate or self pairs in {split}")
        if {label for _, _, label in rows[split]} != {0, 1}:
            raise ValueError(f"{path.name} needs both binary classes in {split}")
    train_pairs = {(first, second) for first, second, _ in rows["train"]}
    test_pairs = {(first, second) for first, second, _ in rows["test"]}
    if test_pairs & (reference | train_pairs):
        raise ValueError(f"{path.name} has overlapping test pairs")
    if "airports" in data and train_pairs & reference:
        raise ValueError(f"{path.name} has fitting pairs in the worldwide reference graph")
    if any(label == 0 and (first, second) in reference for first, second, label in rows["train"]):
        raise ValueError(f"{path.name} has a negative example in the reference graph")
    return data, rows, sha256(raw).hexdigest()


@torch.inference_mode()
def _scores(model, graphs: Subgraphs, batch_size: int) -> np.ndarray:
    model.eval()
    return torch.cat([
        model(graphs[start:start + batch_size]).sigmoid()
        for start in range(0, len(graphs), batch_size)
    ]).numpy()


def _fit(name, graphs, labels, fit, validation, args, *, model_factory=make_model):
    torch.manual_seed(args.seed)
    generator = np.random.default_rng(args.seed)
    model = model_factory(name, args.max_nodes)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    if len(validation):
        validation_graphs = graphs[validation]
        validation_labels = labels[validation].numpy()
    best_auc = -1.0
    best_epoch = 0
    best_state = None
    start_time = perf_counter()

    for epoch in range(1, args.epochs + 1):
        model.train()
        order = generator.permutation(fit)
        for start in range(0, len(order), args.batch_size):
            batch = order[start:start + args.batch_size]
            optimizer.zero_grad(set_to_none=True)
            logits = model(graphs[batch])
            if name == "walkpool":
                loss = F.mse_loss(logits.sigmoid(), labels[batch])
            else:
                loss = F.binary_cross_entropy_with_logits(logits, labels[batch])
            loss.backward()
            optimizer.step()

        if len(validation):
            auc = float(roc_auc_score(validation_labels, _scores(model, validation_graphs, args.batch_size)))
            if auc > best_auc:
                best_auc, best_epoch = auc, epoch
                best_state = deepcopy(model.state_dict())
            if epoch - best_epoch >= args.patience:
                break

    if not len(validation):
        best_auc, best_epoch, best_state = None, epoch, model.state_dict()
    return best_state, {
        "validation_roc_auc": best_auc,
        "best_epoch": best_epoch,
        "epochs_trained": epoch,
        "training_seconds": perf_counter() - start_time,
        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
    }


def _classification_metrics(labels, scores):
    predicted = scores >= 0.5
    return {
        "roc_auc": float(roc_auc_score(labels, scores)) if np.unique(labels).size == 2 else None,
        "average_precision": float(average_precision_score(labels, scores)) if labels.any() else None,
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "accuracy": float(accuracy_score(labels, predicted)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "confusion": confusion_matrix(labels, predicted, labels=[0, 1]).tolist(),
    }


def _cohort(mask, labels, scores):
    metrics = {
        "pairs": int(mask.sum()),
        "positives": int(labels[mask].sum()),
    }
    if mask.any():
        metrics.update({
            name: _classification_metrics(labels[mask], values[mask])
            for name, values in scores.items()
        })
    return metrics


def _within_1500_km(airports, first, second):
    first_lat, first_lon = airports[first]
    second_lat, second_lon = airports[second]
    haversine = (
        sin((second_lat - first_lat) / 2) ** 2
        + cos(first_lat) * cos(second_lat) * sin((second_lon - first_lon) / 2) ** 2
    )
    return 2 * 6371.0088 * asin(sqrt(min(1.0, haversine))) <= 1500


def _latency(predictor, test_pairs, seed):
    generator = np.random.default_rng(seed)
    sample = generator.choice(len(test_pairs), size=100, replace=len(test_pairs) < 100)
    for index in sample[:10]:
        predictor.predict_timed(*test_pairs[index])
    model_times = {name: [] for name in MODEL_NAMES}
    feature_times = []
    total_times = []

    with torch.inference_mode():
        for index in sample:
            start = perf_counter()
            graph = predictor.graph.subgraphs([test_pairs[index]])
            extracted = perf_counter()
            timed = predictor._predict_subgraph_timed(graph)
            total_times.append((perf_counter() - start) * 1000)
            feature_times.append((extracted - start) * 1000)
            for name, result in timed.items():
                model_times[name].append(result["inference_ms"])

    def percentiles(times):
        return {"median_ms": float(np.median(times)), "p95_ms": float(np.percentile(times, 95))}

    return (
        {name: percentiles(times) for name, times in model_times.items()},
        {
            "sample_count": len(sample),
            "warmups": 10,
            "feature_construction": percentiles(feature_times),
            "whole_prediction": percentiles(total_times),
        },
    )


def _write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _run_id(data_digest, settings, states):
    digest = sha256(json.dumps([data_digest, FEATURE_VERSION, settings], sort_keys=True).encode())
    for name in MODEL_NAMES:
        for value in states[name].values():
            digest.update(value.detach().numpy().tobytes())
    return digest.hexdigest()[:16]


def train_dataset(data_path: Path, output_dir: Path, args) -> dict:
    print(f"Preparing {data_path.name}", flush=True)
    data, rows, data_digest = _read_split(data_path)
    if "airports" in data:
        nodes = [airport["id"] for airport in data["airports"]]
    else:
        nodes = {node for split in rows.values() for first, second, _ in split for node in (first, second)}
    graph = ReferenceGraph(data["reference"], nodes, args.max_nodes)
    train_pairs = [(first, second) for first, second, _ in rows["train"]]
    test_pairs = [(first, second) for first, second, _ in rows["test"]]
    labels = torch.tensor([label for _, _, label in rows["train"]], dtype=torch.float32)
    test_labels = np.array([label for _, _, label in rows["test"]], dtype=np.int8)
    fit, validation = np.arange(len(labels)), np.empty(0, dtype=int)
    if "airports" in data:
        fit, validation = train_test_split(
            fit, test_size=0.15, random_state=args.seed, stratify=labels.numpy()
        )
    train_graphs = graph.subgraphs(train_pairs)

    states, fit_metrics = {}, {}
    for name in MODEL_NAMES:
        states[name], fit_metrics[name] = _fit(name, train_graphs, labels, fit, validation, args)
        result = fit_metrics[name]
        auc = result["validation_roc_auc"]
        selection = f"validation ROC AUC {auc:.4f} at epoch" if auc is not None else "fixed epoch"
        print(f"  {name} {selection} {result['best_epoch']} ({result['training_seconds']:.1f}s)", flush=True)

    settings = {
        "seed": args.seed,
        "max_nodes": args.max_nodes,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "patience": args.patience,
        "learning_rate": args.learning_rate,
        "validation_fraction": 0.15 if len(validation) else 0,
    }
    run_id = _run_id(data_digest, settings, states)
    metrics = {
        "dataset": data_path.stem,
        "run_id": run_id,
        "data_digest": data_digest,
        "graph_digest": graph.digest,
        "feature_version": FEATURE_VERSION,
        "settings": settings,
        "fit_count": len(fit),
        "validation_count": len(validation),
        "test_count": len(test_pairs),
        "test_positives": int(test_labels.sum()),
        "reference_edges": graph.edge_count,
        "reference_nodes": len(graph.node_ids),
        "threshold": 0.5,
        "environment": {
            "platform": platform.platform(),
            "cpu": platform.processor(),
            "logical_processors": os.cpu_count(),
            "torch_threads": args.threads,
            "python": platform.python_version(),
            "pytorch": str(torch.__version__),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "always_listed": _classification_metrics(test_labels, np.ones(len(test_labels))),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as temporary:
        staging = Path(temporary)
        for name, state in states.items():
            torch.save({
                "name": name,
                "run_id": run_id,
                "graph_digest": graph.digest,
                "feature_version": FEATURE_VERSION,
                "max_nodes": args.max_nodes,
                "node_ids": graph.node_ids,
                "state_dict": state,
            }, staging / f"{name}.pt")
        predictor = load_predictor(staging, data["reference"], nodes, threads=args.threads)
        scores = {
            name: np.asarray(values)
            for name, values in predictor.predict(test_pairs, args.batch_size).items()
        }
        model_latency, metrics["latency"] = _latency(predictor, test_pairs, args.seed)
        for name, values in scores.items():
            metrics[name] = {
                **_classification_metrics(test_labels, values),
                **fit_metrics[name],
                **model_latency[name],
                "size_bytes": (staging / f"{name}.pt").stat().st_size,
            }

        isolated = np.array([
            not graph.neighbors[first] or not graph.neighbors[second] for first, second in test_pairs
        ])
        metrics["cohorts"] = {"isolated_airport": _cohort(isolated, test_labels, scores)}
        if "airports" in data:
            airports = {
                airport["id"]: (radians(airport["lat"]), radians(airport["lon"]))
                for airport in data["airports"]
            }
            local = np.array([
                not missing and _within_1500_km(airports, first, second)
                for missing, (first, second) in zip(isolated, test_pairs)
            ])
            metrics["cohorts"]["within_1500_km_nonisolated"] = _cohort(local, test_labels, scores)

        predictions = [
            {"source": first, "target": second, "label": label,
             **{name: float(values[index]) for name, values in scores.items()}}
            for index, (first, second, label) in enumerate(rows["test"])
        ]
        _write_json(staging / "predictions.json", predictions)
        _write_json(staging / "metrics.json", metrics)
        for filename in ("seal.pt", "walkpool.pt", "predictions.json", "metrics.json"):
            (staging / filename).replace(output_dir / filename)

    print(
        f"  Run {run_id} test ROC AUC "
        + ", ".join(f"{name} {metrics[name]['roc_auc']:.4f}" for name in MODEL_NAMES),
        flush=True,
    )
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    parser.add_argument("--dataset", choices=("world", "usair", "all"), default="all")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-nodes", type=int, default=DEFAULT_MAX_NODES)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--epochs", type=int, default=18)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--learning-rate", type=float, default=0.002)
    parser.add_argument("--threads", type=int, default=1)
    args = parser.parse_args()
    if min(args.batch_size, args.epochs, args.patience, args.threads) < 1 or args.learning_rate <= 0:
        parser.error("batch size, epochs, patience, learning rate and threads must be positive")
    if args.max_nodes < 4:
        parser.error("max nodes must be at least 4")

    torch.set_num_threads(args.threads)
    torch.use_deterministic_algorithms(True)
    if args.dataset in ("world", "all"):
        train_dataset(args.data_dir / "world.json", args.output_dir / "world", args)
    if args.dataset in ("usair", "all"):
        paths = [args.data_dir / "usair.json", *sorted(args.data_dir.glob("usair-[0-9]*.json"))]
        runs = [train_dataset(path, args.output_dir / path.stem, args) for path in paths]
        summary = {
            "split_count": len(runs),
            "splits": [{"dataset": run["dataset"], "run_id": run["run_id"]} for run in runs],
        }
        for name in MODEL_NAMES:
            auc = [run[name]["roc_auc"] for run in runs]
            summary[name] = {
                "roc_auc_mean": float(np.mean(auc)),
                "roc_auc_std": float(np.std(auc, ddof=1)) if len(auc) > 1 else None,
                "roc_auc_by_split": auc,
            }
        _write_json(args.output_dir / "usair-summary.json", summary)


if __name__ == "__main__":
    main()
