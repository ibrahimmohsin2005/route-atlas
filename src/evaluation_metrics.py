"""Metrics and deterministic sampling for the supplementary worldwide benchmark."""

from collections import defaultdict
from math import asin, cos, log, radians, sin, sqrt

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score


METRICS = ("roc_auc", "average_precision")
HEURISTICS = ("common_neighbors", "adamic_adar", "jaccard", "resource_allocation",
              "preferential_attachment")


def discrimination(labels, scores):
    return {
        "roc_auc": float(roc_auc_score(labels, scores)) if len(set(labels)) == 2 else None,
        "average_precision": float(average_precision_score(labels, scores)) if any(labels) else None,
    }


def heuristic_scores(graph, pairs):
    values = []
    for first, second in pairs:
        left = graph.neighbors[first] - {second}
        right = graph.neighbors[second] - {first}
        common = left & right
        degrees = [len(graph.neighbors[node]) for node in sorted(common)]
        union = len(left | right)
        values.append((len(common), sum(1 / log(degree) for degree in degrees),
                       len(common) / union if union else 0, sum(1 / degree for degree in degrees),
                       len(left) * len(right)))
    return dict(zip(HEURISTICS, np.asarray(values).T, strict=True))


def bootstrap(labels, scores, seed, resamples=1000):
    rng = np.random.default_rng(seed)
    by_class = [np.flatnonzero(labels == label) for label in (0, 1)]
    samples = {name: defaultdict(list) for name in scores}
    for _ in range(resamples):
        rows = np.concatenate([rng.choice(group, size=len(group)) for group in by_class])
        for name, values in scores.items():
            for metric, value in discrimination(labels[rows], values[rows]).items():
                samples[name][metric].append(value)
    return {
        "confidence": 0.95,
        "resamples": resamples,
        "models": {
            name: {metric: np.quantile(values, [0.025, 0.975]).tolist()
                   for metric, values in metrics.items()}
            for name, metrics in samples.items()
        },
    }


def calibration(labels, scores, bins=10):
    bucket = np.minimum((scores * bins).astype(int), bins - 1)
    reliability = []
    for index in range(bins):
        mask = bucket == index
        reliability.append({
            "lower": index / bins,
            "upper": (index + 1) / bins,
            "pairs": int(mask.sum()),
            "mean_score": float(scores[mask].mean()) if mask.any() else None,
            "listed_fraction": float(labels[mask].mean()) if mask.any() else None,
        })
    return {"brier": float(np.mean((labels - scores) ** 2)), "reliability": reliability}


def distances_km(airports, pairs):
    positions = {key: (radians(value["lat"]), radians(value["lon"]))
                 for key, value in airports.items()}
    distances = []
    for first, second in pairs:
        lat1, lon1 = positions[first]
        lat2, lon2 = positions[second]
        arc = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
        distances.append(2 * 6371.0088 * asin(sqrt(min(1, arc))))
    return np.asarray(distances)


def matched_indices(pairs, labels, distances, graph, shared, seed):
    """Match test pairs on distance and both endpoint degree bins."""
    groups = defaultdict(lambda: ([], []))
    for index in np.flatnonzero(shared >= 1):
        first, second = pairs[index]
        degrees = sorted([len(graph.neighbors[first]), len(graph.neighbors[second])])
        bins = tuple(np.searchsorted([2, 5, 15, 50], degrees, side="right"))
        distance_bin = np.searchsorted([500, 1500, 4000], distances[index], side="right")
        groups[(distance_bin, *bins)][labels[index]].append(index)

    generator = np.random.default_rng(seed)
    matched = []
    for negative, positive in groups.values():
        count = min(len(negative), len(positive))
        if count:
            for group in (negative, positive):
                matched.extend(generator.choice(group, size=count, replace=False))
    return np.asarray(sorted(matched), dtype=int)


def ranking_metrics(destinations, scores, positives):
    order = np.lexsort((destinations, -np.asarray(scores)))
    relevant = np.isin(np.asarray(destinations)[order], sorted(positives))
    metrics = {"mrr": 1 / (int(np.flatnonzero(relevant)[0]) + 1) if relevant.any() else 0.0}
    for k in (5, 10, 20):
        hits = int(relevant[:k].sum())
        metrics[f"precision_at_{k}"] = hits / min(k, len(relevant))
        metrics[f"recall_at_{k}"] = hits / len(positives)
    return metrics
