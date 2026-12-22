"""Run supplementary evaluation for the two worldwide Route Atlas models."""

import argparse
from collections import defaultdict
import json
from math import cos, radians, sin
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn

from .evaluation_metrics import (
    METRICS, bootstrap, calibration, discrimination, distances_km, heuristic_scores,
    matched_indices, ranking_metrics,
)
from .models import MODEL_NAMES, Subgraphs, WalkPool, load_predictor, make_model
from .train import _fit, _read_split, _scores, _write_json


class AblatedWalkPool(WalkPool):
    def __init__(self, max_nodes, group):
        super().__init__(max_nodes)
        removed = {"node": (0, 1), "link": (2, 3), "graph": (4,)}[group]
        self.keep_features = [0] + [
            index for index in range(1, 1 + 5 * (self.walk_length - 1))
            if (index - 1) % 5 not in removed
        ]
        self.classifier[0] = nn.Linear(len(self.keep_features), self.classifier[0].out_features)

    def walk_features(self, graph):
        return super().walk_features(graph)[:, self.keep_features]


def with_airport_attributes(graph, subgraphs, pairs, airports):
    """Append geographic unit-vector coordinates and scaled elevation to valid nodes."""
    table = {}
    for airport_id, airport in airports.items():
        lat, lon = radians(airport["lat"]), radians(airport["lon"])
        table[airport_id] = (cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat),
                             airport["elevation_ft"] / 10000)
    features = torch.zeros((*subgraphs.mask.shape, 4))
    for row, (first, second) in enumerate(pairs):
        nodes = graph.enclosing_nodes(*sorted((first, second)))
        features[row, :len(nodes)] = torch.tensor([table[node] for node in nodes])
    return Subgraphs(subgraphs.adjacency, subgraphs.mask,
                     torch.cat((subgraphs.degree, features), dim=-1), subgraphs.drnl)


def airport_attribute_model(name, max_nodes):
    model = make_model(name, max_nodes)
    if name == "seal":
        layer = model.graph_layers[0]
        model.graph_layers[0] = nn.Linear(layer.in_features + 4, layer.out_features)
    else:
        layer = model.encode
        model.encode = nn.Linear(layer.in_features + 4, layer.out_features)
    return model


def ranking(predictor, rows, seed, origin_limit):
    """Score all eligible destinations for sampled origins with a test positive."""
    positives = defaultdict(set)
    excluded = defaultdict(set)
    for first, second, _ in rows["train"]:
        excluded[first].add(second)
        excluded[second].add(first)
    for first, second, label in rows["test"]:
        if label:
            positives[first].add(second)
            positives[second].add(first)
    eligible = sorted(positives)
    generator = np.random.default_rng(seed)
    origins = sorted(generator.choice(eligible, min(len(eligible), origin_limit), replace=False).tolist())
    metrics = {name: defaultdict(list) for name in MODEL_NAMES}
    counts = []
    for origin in origins:
        destinations = [
            other for other in predictor.graph.node_ids
            if other != origin and other not in predictor.graph.neighbors[origin]
            and other not in excluded[origin]
        ]
        counts.append(len(destinations))
        scores = predictor.predict((origin, other) for other in destinations)
        for name, values in scores.items():
            for metric, value in ranking_metrics(destinations, values, positives[origin]).items():
                metrics[name][metric].append(value)
    return {
        "eligible_origins": len(eligible),
        "origin_count": len(origins),
        "origins": origins,
        "candidates_per_origin": counts,
        "held_out_listings_per_origin": [len(positives[origin]) for origin in origins],
        "models": {
            name: {metric: float(np.mean(values)) for metric, values in model.items()}
            for name, model in metrics.items()
        },
    }


def cohort(labels, scores, indices):
    subset = labels[indices]
    return {
        "pairs": len(subset),
        "positives": int(subset.sum()),
        "models": {name: discrimination(subset, values[indices]) for name, values in scores.items()},
    }


def country_incidence(pairs, airports, country):
    return np.asarray([
        airports[first]["country"] == country or airports[second]["country"] == country
        for first, second in pairs
    ], dtype=bool)


def fit_variant(name, train_graphs, test_graphs, train_labels, test_labels, settings,
                factory=make_model, *, matched=None):
    args = SimpleNamespace(**settings)
    fit, validation = train_test_split(
        np.arange(len(train_labels)), test_size=args.validation_fraction,
        random_state=args.seed, stratify=train_labels.numpy(),
    )
    state, training = _fit(name, train_graphs, train_labels, fit, validation, args,
                           model_factory=factory)
    model = factory(name, args.max_nodes)
    model.load_state_dict(state)
    scores = _scores(model, test_graphs, args.batch_size)
    metrics = {"seed": args.seed, **discrimination(test_labels, scores),
               "best_epoch": training["best_epoch"]}
    if matched is not None:
        metrics["matched"] = discrimination(test_labels[matched], scores[matched])
    return metrics


def heuristic_ensemble(graph, train_pairs, labels, test_heuristics, settings):
    """Fit a five-heuristic version of the SEAL §5 ensemble on fitting rows only."""
    fit, _ = train_test_split(
        np.arange(len(labels)), test_size=settings["validation_fraction"],
        random_state=settings["seed"], stratify=labels,
    )
    train = heuristic_scores(graph, (train_pairs[i] for i in fit))
    features = np.column_stack(list(train.values()))
    test = np.column_stack([test_heuristics[key] for key in train])
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(features, labels[fit])
    return model.predict_proba(test)[:, 1]


def evaluate(data_path, artifact_dir, origin_limit):
    data, rows, digest = _read_split(data_path)
    source = json.loads((artifact_dir / "metrics.json").read_text())
    airports = {airport["id"]: airport for airport in data["airports"]}
    predictor = load_predictor(artifact_dir, data["reference"], airports)
    if source["data_digest"] != digest or source["run_id"] != predictor.run_id:
        raise ValueError("Worldwide data and paired run metadata do not match")

    settings = source["settings"]
    seed = settings["seed"]
    seeds = [seed, seed + 1, seed + 2]
    train_pairs = [(first, second) for first, second, _ in rows["train"]]
    test_pairs = [(first, second) for first, second, _ in rows["test"]]
    train_labels = torch.tensor([label for _, _, label in rows["train"]], dtype=torch.float32)
    test_labels = np.asarray([label for _, _, label in rows["test"]], dtype=np.int8)
    graph = predictor.graph
    train_graphs = graph.subgraphs(train_pairs)
    test_graphs = graph.subgraphs(test_pairs)
    scores = {name: _scores(model, test_graphs, settings["batch_size"])
              for name, model in predictor.models.items()}

    repeated = {}
    for name in MODEL_NAMES:
        print(f"Retraining {name} across alternate seeds", flush=True)
        runs = [{"seed": seed, **discrimination(test_labels, scores[name]),
                 "best_epoch": source[name]["best_epoch"]}]
        runs.extend(fit_variant(name, train_graphs, test_graphs, train_labels, test_labels,
                                dict(settings, seed=alternate)) for alternate in seeds[1:])
        repeated[name] = {"runs": runs}
        for metric in METRICS:
            values = [run[metric] for run in runs]
            repeated[name][metric] = {"mean": float(np.mean(values)),
                                      "std": float(np.std(values, ddof=1))}

    ablations = {}
    for group in ("node", "link", "graph"):
        print(f"Retraining WalkPool without {group} walk features", flush=True)
        ablations[f"without_{group}"] = fit_variant(
            "walkpool", train_graphs, test_graphs, train_labels, test_labels, settings,
            lambda _, max_nodes: AblatedWalkPool(max_nodes, group),
        )

    print("Retraining both models with airport attributes", flush=True)
    heuristics = heuristic_scores(graph, test_pairs)
    ensemble = heuristic_ensemble(graph, train_pairs, train_labels.numpy(), heuristics, settings)
    distances = distances_km(airports, test_pairs)
    hard = matched_indices(test_pairs, test_labels, distances, graph, heuristics["common_neighbors"], seed)
    attribute_train = with_airport_attributes(graph, train_graphs, train_pairs, airports)
    attribute_test = with_airport_attributes(graph, test_graphs, test_pairs, airports)
    attributes = {
        name: fit_variant(name, attribute_train, attribute_test, train_labels, test_labels,
                          settings, airport_attribute_model, matched=hard)
        for name in MODEL_NAMES
    }

    country = "United States"
    train_keep = ~country_incidence(train_pairs, airports, country)
    country_test = country_incidence(test_pairs, airports, country)
    country_result = cohort(test_labels, scores, country_test)
    country_result["country"] = country
    country_result["train_count"] = int(train_keep.sum())
    country_result["original"] = country_result["models"]
    country_result["models"] = {}
    for name in MODEL_NAMES:
        print(f"Retraining {name} without labels incident to the {country}", flush=True)
        result = fit_variant(
            name, train_graphs[train_keep], test_graphs[country_test],
            train_labels[train_keep], test_labels[country_test], settings,
        )
        country_result["models"][name] = {metric: result[metric] for metric in METRICS}

    domestic = np.asarray([airports[first]["country"] == airports[second]["country"]
                           for first, second in test_pairs])
    print(f"Evaluating matched test pairs and ranking destinations for {origin_limit} origins", flush=True)
    return {
        "schema_version": 1,
        "source_run_id": predictor.run_id,
        "split_digest": digest,
        "evaluation_seed": seed,
        "test_pairs": len(test_labels),
        "test_positives": int(test_labels.sum()),
        "heuristics": {name: discrimination(test_labels, values) for name, values in heuristics.items()},
        "heuristic_ensemble": {
            **discrimination(test_labels, ensemble),
            "matched": discrimination(test_labels[hard], ensemble[hard]),
        },
        "repeated_training": {"seeds": seeds, "models": repeated},
        "bootstrap": bootstrap(test_labels, scores, seed),
        "calibration": {name: calibration(test_labels, values) for name, values in scores.items()},
        "hard_negatives": dict(cohort(test_labels, scores, hard), test_indices=hard.tolist()),
        "geography": {
            "within_1500_km": cohort(test_labels, scores, distances <= 1500),
            "over_1500_to_4000_km": cohort(test_labels, scores, (distances > 1500) & (distances <= 4000)),
            "over_4000_km": cohort(test_labels, scores, distances > 4000),
            "same_country": cohort(test_labels, scores, domestic),
            "different_country": cohort(test_labels, scores, ~domestic),
        },
        "walkpool_ablations": ablations,
        "airport_attributes": attributes,
        "country_holdout": country_result,
        "ranking": ranking(predictor, rows, seed, origin_limit),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/world.json"))
    parser.add_argument("--checkpoints", type=Path, default=Path("artifacts/world"))
    parser.add_argument("--output", type=Path, default=Path("artifacts/evaluation.json"))
    parser.add_argument("--origins", type=int, default=48)
    args = parser.parse_args()
    if args.origins < 1:
        parser.error("--origins must be positive")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    result = evaluate(args.data, args.checkpoints, args.origins)
    _write_json(args.output, result)


if __name__ == "__main__":
    main()
