"""Validate a matched run once. Prediction code never needs the historical labels."""
import json
from pathlib import Path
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
        self.pairs = {tuple(pair) for pair in data["pairs"]}
        neighbors = self.predictor.graph.neighbors
        if len(self.pairs) != len(data["pairs"]) or len(self.pairs) != metrics["test_count"] or any(
            a >= b or a not in neighbors or b in neighbors[a] or b not in neighbors for a,b in self.pairs
        ):
            raise ValueError("Invalid test partition")
        if not set(map(tuple, data.get("disagreement_pairs", []))) <= self.pairs:
            raise ValueError("Invalid disagreement partition")
        self.catalog = dict(
            run_id=self.run_id, snapshot="Historical routes · OpenFlights via Kaggle",
            airports=data["airports"],
            disagreement_pairs=data.get("disagreement_pairs", []),
            latency_sample_count=metrics["latency"]["sample_count"], pairs=data["pairs"], metrics={k:metrics[k] for k in MODEL_NAMES},
        )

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

    return service,reveal
