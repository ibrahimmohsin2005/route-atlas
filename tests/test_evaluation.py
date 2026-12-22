import numpy as np
import torch

from src import evaluate
from src.evaluate import AblatedWalkPool, country_incidence, ranking
from src.evaluation_metrics import calibration, heuristic_scores, matched_indices, ranking_metrics
from src.models import ReferenceGraph


def test_heuristics_remove_candidate_edge_and_use_reference_degrees():
    graph = ReferenceGraph([(1, 2), (1, 3), (2, 3), (2, 4)])
    scores = heuristic_scores(graph, [(1, 2)])
    assert scores["common_neighbors"][0] == 1
    assert scores["jaccard"][0] == 0.5
    assert scores["resource_allocation"][0] == 0.5
    assert scores["preferential_attachment"][0] == 2
    assert np.isclose(scores["adamic_adar"][0], 1 / np.log(2))


def test_hard_matching_uses_both_classes_and_requires_shared_neighbor():
    graph = ReferenceGraph([(node, 8) for node in range(1, 7)])
    pairs = [(1, 2), (1, 3), (1, 4), (1, 5), (1, 6)]
    indices = matched_indices(pairs, np.array([0, 1, 0, 1, 0]),
                              np.array([200, 300, 3200, 1400, 1400]),
                              graph, np.array([1, 1, 1, 1, 0]), 42)
    assert indices.tolist() == [0, 1]


def test_reliability_bins_include_one_and_preserve_empty_bins():
    result = calibration(np.array([0, 1, 1]), np.array([0, 1, 0.5]), bins=4)
    assert result["brier"] == 0.25 / 3
    assert [bucket["pairs"] for bucket in result["reliability"]] == [1, 0, 1, 1]
    assert result["reliability"][1]["listed_fraction"] is None


def test_ranking_ties_use_the_destination_id():
    result = ranking_metrics([3, 1, 2], [0.6] * 3, {2, 3})
    assert result["mrr"] == 0.5
    assert result["precision_at_5"] == 2 / 3
    assert result["recall_at_5"] == 1


def test_full_candidate_ranking_excludes_reference_and_both_training_labels():
    class Stub:
        graph = ReferenceGraph([(1, 2)], range(1, 7))

        def predict(self, pairs):
            pairs = list(pairs)
            for origin, destination in pairs:
                assert tuple(sorted((origin, destination))) not in {(1, 2), (1, 3), (1, 4)}
                assert origin != destination
            return {name: [0.0] * len(pairs) for name in ("seal", "walkpool")}

    result = ranking(Stub(), {"train": [(1, 3, 0), (1, 4, 1)], "test": [(1, 5, 1)]}, 42, 10)
    assert result["origins"] == [1, 5]
    assert result["candidates_per_origin"] == [2, 5]
    assert result["models"]["seal"]["mrr"] == 1


def test_walkpool_feature_ablations_preserve_candidate_attention():
    assert AblatedWalkPool(24, "node").keep_features == [0, 3, 4, 5, 8, 9, 10, 13, 14, 15]
    assert AblatedWalkPool(24, "link").keep_features == [0, 1, 2, 5, 6, 7, 10, 11, 12, 15]
    assert AblatedWalkPool(24, "graph").keep_features == [0, 1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14]


def test_retrained_variant_reports_matched_scores_on_requested_rows(monkeypatch):
    model = torch.nn.Linear(1, 1)
    monkeypatch.setattr(evaluate, "_fit", lambda *args, **kwargs: (model.state_dict(), {"best_epoch": 1}))
    monkeypatch.setattr(evaluate, "_scores", lambda *args: np.array([0.8, 0.7, 0.1, 0.9]))
    result = evaluate.fit_variant(
        "seal", None, None, torch.tensor([0, 1] * 10), np.array([0, 1, 0, 1]),
        {"validation_fraction": 0.2, "seed": 42, "max_nodes": 24, "batch_size": 4},
        lambda *_: model, matched=np.array([0, 1]),
    )
    assert result["roc_auc"] == 0.75
    assert result["matched"] == {"roc_auc": 0.0, "average_precision": 0.5}


def test_country_holdout_identifies_either_endpoint_including_cross_border_pairs():
    airports = {
        1: {"country": "United States"},
        2: {"country": "Canada"},
        3: {"country": "United States"},
        4: {"country": "Mexico"},
    }
    pairs = [(1, 2), (2, 3), (1, 3), (2, 4)]
    incident = country_incidence(pairs, airports, "United States")
    assert incident.tolist() == [True, True, True, False]
    assert np.flatnonzero(~incident).tolist() == [3]


def test_ensemble_fits_on_training_rows_and_preserves_test_order():
    graph = ReferenceGraph([(1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7)])
    pairs = [(1, 3), (1, 4), (2, 4), (2, 5), (3, 5), (3, 6), (4, 6), (4, 7)]
    labels = np.asarray([1, 0] * 4)
    test = [(1, 7), (5, 7)]
    settings = dict(validation_fraction=0.25, seed=42)
    scores = evaluate.heuristic_ensemble(graph, pairs, labels, heuristic_scores(graph, test), settings)
    reverse = evaluate.heuristic_ensemble(graph, pairs, labels, heuristic_scores(graph, test[::-1]), settings)
    assert np.allclose(reverse, scores[::-1])
    assert 0 < scores[0] < scores[1] < 1
