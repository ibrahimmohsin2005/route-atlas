"""Check the exported run end to end after preparing, fitting and exporting."""
from pathlib import Path
import json

import pytest
from fastapi.testclient import TestClient


ROOT = Path("artifacts/world")
pytestmark = pytest.mark.skipif(not (ROOT / "catalog.json").exists(), reason="run src.export first")


def read(path):
    return json.loads(path.read_text())


def test_partition_and_reveal():
    from space.service import load_service
    service, reveal = load_service(ROOT)
    world = read(Path("data/world.json"))
    reference = set(map(tuple, world["reference"]))
    train = {(a,b) for a,b,_ in world["train"]}
    assert not reference & train and not train & service.pairs and not reference & service.pairs
    assert set(service.catalog) == {"snapshot","run_id","latency_sample_count","airports","pairs","metrics","disagreement_pairs"}
    assert len(world["test"]) == len(service.pairs)
    for a,b,label in world["test"]:
        assert a < b and (a,b) in service.pairs
        assert reveal(b,a)["listed"] == bool(label)


def test_saved_results_match_live_comparisons():
    from space.service import ComparisonService
    service = ComparisonService(ROOT)
    records = read(ROOT / "predictions.json")
    ids = [(r["source"],r["target"]) for r in records]
    assert set(ids) == service.pairs
    results = service.predictor.predict(ids, batch_size=128)
    disagreements = []
    for i,(a,b) in enumerate(ids):
        for name, scores in results.items():
            assert scores[i] == pytest.approx(records[i][name], abs=1e-6)
        if (results["seal"][i] >= .5) != (results["walkpool"][i] >= .5):
            disagreements.append([a,b])
    assert sorted(disagreements) == service.catalog["disagreement_pairs"]


def test_api_masks_answers_and_rejects_invalid_input():
    from space.api import app
    client = TestClient(app)
    catalog = client.get("/api/pairs").json()
    a,b = catalog["disagreement_pairs"][0]
    response = client.post("/api/compare",json={"a":b,"b":a}).json()
    assert set(response) == {"run_id","pair","models","shared","shared_count"}
    assert response["pair"] == [a,b] and response["run_id"] == catalog["run_id"]
    assert {result["label"] for result in response["models"].values()} == {True, False}
    for path in ("/api/reveal","/api/compare"):
        for bad in (a,True,0,"3",-1,None,float(b)):
            assert client.post(path,json={"a":a,"b":bad}).status_code == 422


def test_api_explores_reference_training_and_unlisted_pairs():
    from space.api import app, service
    from src.models import ReferenceGraph
    from src.prepare import read_world_archive

    client = TestClient(app)
    world = read(Path("data/world.json"))
    _, historical, _ = read_world_archive()
    reference = tuple(world["reference"][0])
    train = next((a, b) for a, b, label in world["train"] if label)
    unlisted = next((a, b) for a, b, label in world["train"] if not label)
    for a, b in (reference, train, unlisted):
        assert (a, b) not in service.pairs
        response = client.post("/api/compare", json={"a": b, "b": a})
        assert response.status_code == 200
        assert response.json()["pair"] == [a, b]
        assert "listed" not in response.json()
        record = client.post("/api/reveal", json={"a": b, "b": a}).json()
        assert record["listed"] == ((a, b) in historical)
        assert record["carriers"] == sorted(historical.get((a, b), ()))

    graph = service.predictor.graph
    masked = ReferenceGraph(
        [edge for edge in world["reference"] if tuple(edge) != reference], graph.node_ids, graph.max_nodes
    )
    result = graph.subgraphs([reference, reference[::-1]])
    expected = masked.subgraphs([reference, reference[::-1]])
    for actual, without_edge in zip(vars(result).values(), vars(expected).values(), strict=True):
        assert actual.equal(without_edge)
    a, b = reference
    context = client.post("/api/compare", json={"a": a, "b": b}).json()
    common = masked.neighbors[a] & masked.neighbors[b]
    assert context["shared_count"] == len(common)
    assert [airport["id"] for airport in context["shared"]] == sorted(
        common, key=lambda airport_id: (-len(masked.neighbors[airport_id]), airport_id)
    )[:3]
