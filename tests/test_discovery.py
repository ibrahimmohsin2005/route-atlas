"""Check destination discovery and sensitivity against the exported graph."""
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from src.models import MODEL_NAMES, Predictor, ReferenceGraph


ROOT = Path("artifacts/world")
pytestmark = pytest.mark.skipif(not (ROOT / "catalog.json").exists(), reason="run src.export first")


@pytest.fixture(scope="module")
def api():
    from space.api import app, service

    return TestClient(app), service


def test_discovery_excludes_both_training_labels_and_recovers_full_rank(api):
    client, service = api
    world = json.loads(Path("data/world.json").read_text())
    historical = json.loads((ROOT / "answers.json").read_text())["historical_records"]
    origin = next(a for a, b, label in world["test"] if label)
    blocked = {origin}
    for a, b, *_ in world["reference"] + world["train"]:
        if a == origin:
            blocked.add(b)
        if b == origin:
            blocked.add(a)
    candidates = sorted(service.airports.keys() - blocked)
    hidden = {node for node in candidates if f"{min(origin, node)}-{max(origin, node)}" in historical}
    assert hidden
    assert len(candidates) - len(hidden) > 20

    def predict(pairs):
        assert list(pairs) == [(origin, node) for node in candidates]
        return {
            "seal": [0.25 if node in hidden else 0.75 for node in candidates],
            "walkpool": [0.75 if node in hidden else 0.25 for node in candidates],
        }

    with patch.object(service.predictor, "predict", side_effect=predict) as inference:
        discovery = client.post("/api/discover", json={"a": origin}).json()
        assert set(discovery) == {"run_id", "origin", "candidates", "models"}
        assert discovery["candidates"] == len(candidates)
        assert discovery["models"]["seal"] == [
            {"id": node, "score": 0.75} for node in sorted(set(candidates) - hidden)[:20]
        ]
        assert all(set(row) == {"id", "score"} for name in MODEL_NAMES for row in discovery["models"][name])
        reveal = client.post("/api/recover", json={"a": origin}).json()
        assert inference.call_count == 1
        service._rank_cached.cache_clear()
    assert reveal["hidden"] == len(hidden)
    assert reveal["models"]["seal"] == {"listed": [False] * 20, "first_rank": len(candidates) - len(hidden) + 1}
    assert reveal["models"]["walkpool"] == {"listed": [True] * min(20, len(hidden)) + [False] * max(0, 20 - len(hidden)),
                                            "first_rank": 1}
    for path in ("/api/discover", "/api/recover"):
        assert client.post(path, json={"a": True}).status_code == 422


def test_explanation_masks_target_and_reextracts_perturbed_input(api):
    client, service = api
    graph = service.predictor.graph
    reference = [tuple(edge) for edge in json.loads((ROOT / "catalog.json").read_text())["reference"]]
    pair = next(edge for edge in reference if graph.neighbors[edge[0]] & graph.neighbors[edge[1]])
    response = client.post("/api/explain", json=dict(a=pair[1], b=pair[0]))
    assert response.status_code == 200
    result = response.json()
    assert result["pair"] == result["nodes"][:2] == list(pair)
    nodes = set(result["nodes"])
    assert len(nodes) <= graph.max_nodes
    assert set(result["shared"]) == nodes & graph.neighbors[pair[0]] & graph.neighbors[pair[1]]
    assert {(edge["a"], edge["b"]) for edge in result["edges"]} == {
        edge for edge in reference if set(edge) <= nodes and edge != pair
    }
    original_scores = service.predictor.predict([pair])
    for edge in result["edges"][:3]:
        removed = edge["a"], edge["b"]
        rebuilt = ReferenceGraph([item for item in reference if item != removed], graph.node_ids, graph.max_nodes)
        predictor = Predictor(rebuilt, service.predictor.models, service.run_id)
        perturbed = predictor.predict([pair])
        assert edge["delta"] == pytest.approx({name: original_scores[name][0] - perturbed[name][0] for name in MODEL_NAMES}, abs=1e-6)
    assert service.predictor.predict([pair]) == original_scores


def test_karachi_live_rankings_match_archive_and_pair_scores(api):
    _, service = api
    origin = next(a["id"] for a in service.catalog["airports"] if a["code"] == "KHI")
    ranking = service.discover(origin)
    records = service.recover(origin)
    assert "train_pairs" not in service.catalog
    assert "hidden" not in ranking
    positives = {b if a == origin else a for a, b, label in json.loads(Path("data/world.json").read_text())["test"]
                 if origin in (a, b) and label}
    assert records["hidden"] == len(positives)
    for name, destinations in ranking["models"].items():
        assert len(destinations) == 20
        assert records["models"][name]["listed"] == [item["id"] in positives for item in destinations]
        for item in destinations[:3]:
            scores = service.compare(item["id"], origin)["models"]
            assert scores[name]["score"] == pytest.approx(item["score"], abs=1e-6)
