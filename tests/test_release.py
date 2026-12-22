import json
from pathlib import Path
from unittest.mock import patch

import pytest
import torch

from space.app import _load_staged_service
from src.models import FEATURE_VERSION, MODEL_NAMES, Predictor, ReferenceGraph, make_model
from tools.stage_release import stage_release


def _write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


@pytest.fixture
def source(tmp_path):
    source = tmp_path / "world"
    source.mkdir()
    reference = [(1, 3), (2, 3), (2, 4), (3, 4)]
    pairs = [(1, 2), (1, 4)]
    graph = ReferenceGraph(reference)
    torch.set_num_threads(1)
    torch.manual_seed(42)
    models = {name: make_model(name) for name in MODEL_NAMES}
    predictor = Predictor(graph, models, "local-release-test")
    scores = predictor.predict(pairs)
    metrics = {
        "run_id": predictor.run_id,
        "data_digest": "dataset-hash",
        "graph_digest": graph.digest,
        "feature_version": FEATURE_VERSION,
        "threshold": 0.5,
        "settings": {"max_nodes": graph.max_nodes},
        "test_count": 2,
        "fit_count": 0,
        "validation_count": 0,
        "test_positives": 1,
        "latency": {"sample_count": 100},
        "environment": {"python": "3.11"},
    }
    for name, model in models.items():
        path = source / f"{name}.pt"
        torch.save({
            "name": name,
            "run_id": predictor.run_id,
            "graph_digest": graph.digest,
            "feature_version": FEATURE_VERSION,
            "max_nodes": graph.max_nodes,
            "node_ids": graph.node_ids,
            "state_dict": model.state_dict(),
        }, path)
        positive, negative = (int(score >= 0.5) for score in scores[name])
        metrics[name] = {
            "size_bytes": path.stat().st_size,
            "roc_auc": 0.5,
            "average_precision": 0.5,
            "f1": 0.5,
            "confusion": [[1 - negative, negative], [1 - positive, positive]],
        }
    _write_json(source / "metrics.json", metrics)
    _write_json(source / "predictions.json", [
        {"source": first, "target": second, "label": int(index == 0),
         **{name: values[index] for name, values in scores.items()}}
        for index, (first, second) in enumerate(pairs)
    ])
    _write_json(source / "catalog.json", {
        "run_id": predictor.run_id, "reference": reference, "pairs": pairs, "train_pairs": [],
        "airports": [{"id": node} for node in graph.node_ids],
    })
    _write_json(source / "answers.json", {
        "run_id": predictor.run_id, "records": {"1-2": ["Fixture airline"]},
        "historical_records": {"1-2": ["Fixture airline"], **{f"{a}-{b}": [] for a, b in reference}},
    })
    return source


def _load_space(output):
    space = output / "space"
    return _load_staged_service(space / "artifacts" / "world", space / "release.json")


def test_local_space_stages_separate_models_and_verified_records(source, tmp_path):
    output = tmp_path / "release"
    assert stage_release(source, output) == "local-release-test"
    for name in MODEL_NAMES:
        model_files = {file.name for file in (output / name).iterdir()}
        assert model_files == {f"{name}.pt", "model.json", "models.py", "README.md", "requirements.txt"}
    assert not (output / "space" / "artifacts" / "world" / "predictions.json").exists()

    service, reveal = _load_space(output)
    assert {airport["id"] for airport in service.catalog["airports"]} == {1, 2, 3, 4}
    assert service.pairs == {(1, 2), (1, 4)}
    assert service.compare(2, 1)["pair"] == [1, 2]
    assert reveal(1, 2)["carriers"] == ["Fixture airline"]
    assert not reveal(1, 4)["listed"]
    for pair in ((1, 3), (2, 4)):
        assert service.compare(*pair)["pair"] == list(pair)
        assert reveal(*pair)["listed"]
        assert reveal(*pair)["carriers"] == []
    with pytest.raises(FileExistsError):
        stage_release(source, output)

    records = output / "space" / "artifacts" / "world" / "answers.json"
    records.write_bytes(records.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="checksum mismatch for answers.json"):
        _load_space(output)


def test_pinned_space_requires_exact_hub_weights(source, tmp_path):
    output = tmp_path / "release"
    pins = {
        name: {"repo_id": f"sample/route-atlas-{name}", "revision": str(index) * 40}
        for index, name in enumerate(MODEL_NAMES)
    }
    stage_release(source, output, pins)
    artifact_dir = output / "space" / "artifacts" / "world"
    assert not list(artifact_dir.glob("*.pt"))

    def get_checkpoint(*, repo_id, filename, revision, token):
        assert pins[Path(filename).stem] == {"repo_id": repo_id, "revision": revision}
        assert token is False
        return str(source / filename)

    with patch("huggingface_hub.hf_hub_download", side_effect=get_checkpoint) as download:
        service, _ = _load_space(output)
        assert service.run_id == "local-release-test"
        assert download.call_count == 2
    with patch("huggingface_hub.hf_hub_download", return_value=source / "metrics.json"):
        with pytest.raises(ValueError, match="checksum mismatch for seal.pt"):
            _load_space(output)


def test_inconsistent_answers_leave_no_staged_output(source, tmp_path):
    answers_path = source / "answers.json"
    answers = json.loads(answers_path.read_text())
    del answers["historical_records"]["1-2"]
    answers["records"] = {"1-4": ["Different fixture airline"]}
    answers["historical_records"].update(answers["records"])
    _write_json(answers_path, answers)
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="records and measured labels differ"):
        stage_release(source, output)
    assert not output.exists()
