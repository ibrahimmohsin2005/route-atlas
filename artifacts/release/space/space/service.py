"""Validate a matched run once. Prediction code never needs the historical labels."""
import json
from functools import lru_cache
from pathlib import Path
from threading import Lock
from src.models import load_predictor, MODEL_NAMES


class ComparisonService:
    def __init__(self, root: Path):
        data = json.loads((root/"catalog.json").read_text())
        metrics = json.loads((root/"metrics.json").read_text())
        self.run_id = data["run_id"]
        self.airports = {a["id"]:a for a in data["airports"]}
        self.predictor = load_predictor(root, data["reference"], self.airports)
        if self.run_id != self.predictor.run_id or self.run_id != metrics["run_id"]:
            raise ValueError("Mismatched model, catalog or benchmark")
        neighbors = self.predictor.graph.neighbors
        self.pairs = self._partition(data.get("pairs"), metrics["test_count"], "test")
        train = self._partition(data.get("train_pairs"), metrics["fit_count"] + metrics["validation_count"], "training")
        if train & self.pairs:
            raise ValueError("The training and test partitions overlap")
        self.excluded = {a: set(connected) | {a} for a, connected in neighbors.items()}
        for a, b in train:
            self.excluded[a].add(b)
            self.excluded[b].add(a)
        self._rank_cached = lru_cache(maxsize=32)(self._rank_origin)
        self._rank_lock = Lock()
        if not set(map(tuple, data.get("disagreement_pairs", []))) <= self.pairs:
            raise ValueError("Invalid disagreement partition")
        self.catalog = dict(
            run_id=self.run_id, snapshot="Historical routes · OpenFlights via Kaggle",
            airports=data["airports"],
            disagreement_pairs=data.get("disagreement_pairs", []),
            latency_sample_count=metrics["latency"]["sample_count"], pairs=data["pairs"], metrics={k:metrics[k] for k in MODEL_NAMES},
        )

    def _partition(self, rows, count, name):
        if not isinstance(rows, list) or len(rows) != count:
            raise ValueError(f"Invalid {name} partition")
        neighbors = self.predictor.graph.neighbors
        pairs = set()
        for row in rows:
            if not isinstance(row, list) or len(row) != 2 or any(type(node) is not int for node in row):
                raise ValueError(f"Invalid {name} partition")
            a, b = row
            if a >= b or a not in neighbors or b not in neighbors or b in neighbors[a] or (a, b) in pairs:
                raise ValueError(f"Invalid {name} partition")
            pairs.add((a, b))
        return pairs

    def _rank_origin(self, origin):
        destinations = sorted(self.airports.keys() - self.excluded[origin])
        scores = self.predictor.predict((origin, destination) for destination in destinations)
        rankings = {}
        for name in MODEL_NAMES:
            rows = list(zip(destinations, scores[name], strict=True))
            if any(not 0 <= score <= 1 for _, score in rows):
                raise RuntimeError("Invalid model output")
            rankings[name] = tuple(sorted(rows, key=lambda row: (-row[1], row[0])))
        return rankings

    def rankings(self, origin):
        if type(origin) is not int or origin not in self.airports:
            raise ValueError("Choose an airport from the catalog using its integer ID.")
        with self._rank_lock:
            return self._rank_cached(origin)

    def discover(self, origin):
        rankings = self.rankings(origin)
        return dict(run_id=self.run_id, origin=origin, candidates=len(rankings["seal"]), models={
            name: [dict(id=node, score=score) for node, score in ranking[:20]]
            for name, ranking in rankings.items()
        })

    def explain(self, a, b):
        pair = self.pair(a, b)
        graph = self.predictor.graph
        nodes = graph.enclosing_nodes(*pair)
        adjacency = graph.subgraphs([pair]).adjacency[0]
        index_edges = adjacency.triu(diagonal=1).nonzero().tolist()
        edges = sorted(tuple(sorted((nodes[left], nodes[right]))) for left, right in index_edges)
        scores = self.predictor.predict([pair] * (len(edges) + 1), removed_edges=[None, *edges])
        shared = [node for index, node in enumerate(nodes[2:], start=2)
                  if adjacency[0, index] and adjacency[1, index]]
        return dict(run_id=self.run_id, pair=list(pair), nodes=nodes, shared=shared, edges=[
            dict(a=first, b=second, delta={name: scores[name][0] - scores[name][index] for name in MODEL_NAMES})
            for index, (first, second) in enumerate(edges, start=1)
        ])

    def pair(self, a, b):
        if type(a) is not int or type(b) is not int or a == b or a not in self.airports or b not in self.airports:
            raise ValueError("Choose two different airports from the catalog using integer IDs.")
        return tuple(sorted((a,b)))

    def compare(self, a, b):
        a,b = self.pair(a,b)
        results = self.predictor.predict_timed(a,b)
        for name in MODEL_NAMES:
            result = results[name]
            if not 0 <= result["score"] <= 1:
                raise RuntimeError("Invalid model output")
            result["label"] = result["score"] >= 0.5
        graph = self.predictor.graph.neighbors
        common = (graph[a] - {b}) & (graph[b] - {a})
        selected = sorted(common,key=lambda k:(-len(graph[k]),k))[:3]
        return dict(run_id=self.run_id,pair=[a,b],models=results,
                    shared_count=len(common),shared=[self.airports[k] for k in selected])


def load_service(root="artifacts/world"):
    service = ComparisonService(Path(root))
    answers = json.loads((Path(root)/"answers.json").read_text())
    if answers["run_id"] != service.run_id:
        raise ValueError("The answer table is from a different run")
    benchmark_keys = {f"{a}-{b}" for a, b in service.pairs}
    if (len(answers["records"]) != service.catalog["metrics"]["seal"]["confusion"][1][0]
            + service.catalog["metrics"]["seal"]["confusion"][1][1]
            or not answers["records"].keys() <= benchmark_keys):
        raise ValueError("The answer table does not match the test partition")
    historical_records = answers.get("historical_records")
    if historical_records is None:
        raise ValueError("The answer table needs a fresh export of the historical archive")
    if {key: historical_records[key] for key in benchmark_keys & historical_records.keys()} != answers["records"]:
        raise ValueError("The historical records do not match the test partition")
    for a, neighbors in service.predictor.graph.neighbors.items():
        if any(f"{a}-{b}" not in historical_records for b in neighbors if a < b):
            raise ValueError("The historical records omit a reference route")

    def reveal(a,b):
        a,b = service.pair(a,b)
        carriers = historical_records.get(f"{a}-{b}")
        return dict(run_id=service.run_id,pair=[a,b],listed=carriers is not None,carriers=carriers or [])

    def recover(origin):
        rankings = service.rankings(origin)
        hidden = {node for node, _ in rankings["seal"] if
                  f"{min(origin, node)}-{max(origin, node)}" in historical_records}
        return dict(run_id=service.run_id, origin=origin, hidden=len(hidden), models={
            name: dict(
                listed=[node in hidden for node, _ in ranking[:20]],
                first_rank=next((rank for rank, (node, _) in enumerate(ranking, start=1)
                                 if node in hidden), None),
            )
            for name, ranking in rankings.items()
        })

    service.recover = recover
    return service,reveal
