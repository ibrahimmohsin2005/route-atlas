import tempfile
import unittest
from pathlib import Path

import torch

from src.models import (
    FEATURE_VERSION,
    MODEL_NAMES,
    Predictor,
    ReferenceGraph,
    WalkPool,
    load_predictor,
    make_model,
)


class SubgraphTests(unittest.TestCase):
    def test_target_mask_and_reverse_pair_are_feature_invariant(self):
        reference = [(10, 30), (20, 30), (10, 40), (30, 40), (10, 50)]
        absent = ReferenceGraph(reference, [60]).subgraphs([(10, 20)])
        present = ReferenceGraph([*reference, (10, 20)], [60]).subgraphs([(10, 20), (20, 10)])
        self.assertFalse(present.adjacency[:, 0, 1].any())
        self.assertFalse(present.adjacency[:, 1, 0].any())
        self.assertEqual(sorted(absent.drnl[0, absent.mask[0]].tolist()), [0, 1, 1, 2, 3])
        for name in ("adjacency", "mask", "degree", "drnl"):
            torch.testing.assert_close(getattr(absent, name)[0], getattr(present, name)[0])
            torch.testing.assert_close(getattr(absent, name)[0], getattr(present, name)[1])

    def test_shared_nodes_survive_the_neighbor_bound(self):
        reference = [
            *((10, neighbor) for neighbor in range(30, 54)),
            *((20, neighbor) for neighbor in range(52, 70)),
        ]
        graph = ReferenceGraph(reference, max_nodes=4).subgraphs([(10, 20)])
        self.assertEqual(graph.drnl.flatten().tolist(), [1, 1, 2, 2])
        self.assertEqual(graph.mask.sum().item(), 4)

    def test_walk_features_match_the_triangle_perturbation(self):
        graph = ReferenceGraph([(10, 30), (20, 30)], [40, 50], max_nodes=6)
        model = WalkPool(graph.max_nodes)
        with torch.no_grad():
            model.query.weight.zero_()
            model.query.bias.zero_()
            features = model.walk_features(graph.subgraphs([(10, 20), (40, 50)]))
        torch.testing.assert_close(features[0, :6], torch.tensor([0, 1, 1, 0.5, 1, -0.5]))
        torch.testing.assert_close(features[0, 6:11], torch.tensor([0.5, 0, 0.75, 0, 0.75]))
        torch.testing.assert_close(features[1, :6], torch.tensor([0, 2, 0, 0, 0, 2]).float())


class PredictorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_reload_batch_single_and_incompatible_graph(self):
        reference = [(10, 30), (20, 30), (20, 40), (30, 70), (40, 70)]
        graph = ReferenceGraph(reference, [50, 60])
        torch.manual_seed(42)
        models = {name: make_model(name) for name in MODEL_NAMES}
        predictor = Predictor(graph, models, "test-run")
        pairs = [(10, 20), (50, 60), (20, 10)]
        expected = predictor.predict(pairs)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for name, model in models.items():
                torch.save({
                    "name": name,
                    "run_id": predictor.run_id,
                    "graph_digest": graph.digest,
                    "feature_version": FEATURE_VERSION,
                    "max_nodes": graph.max_nodes,
                    "node_ids": graph.node_ids,
                    "state_dict": model.state_dict(),
                }, path / f"{name}.pt")
            reloaded = load_predictor(path, reversed(reference))
            self.assertEqual(reloaded.run_id, "test-run")
            for name, values in reloaded.predict(pairs, batch_size=2).items():
                self.assertEqual(values[0], values[2])
                for actual, target in zip(values, expected[name]):
                    self.assertAlmostEqual(actual, target, places=6)
                    self.assertTrue(0 <= actual <= 1)
            for name, result in reloaded.predict_timed(20, 10).items():
                self.assertAlmostEqual(result["score"], expected[name][0], places=6)
                self.assertGreater(result["inference_ms"], 0)
            with self.assertRaisesRegex(ValueError, "reference graph"):
                load_predictor(path, reference[:-1])

    def test_models_train_with_an_isolated_pair_in_the_batch(self):
        reference = [(10, 30), (20, 30), (30, 40), (10, 40), (40, 70)]
        graph = ReferenceGraph(reference, [50, 60]).subgraphs([(10, 20), (50, 60)])
        torch.manual_seed(42)
        for name in MODEL_NAMES:
            with self.subTest(name=name):
                model = make_model(name)
                model(graph).sum().backward()
                self.assertTrue(all(
                    parameter.grad is not None and parameter.grad.isfinite().all()
                    for parameter in model.parameters()
                ))
                if name == "walkpool":
                    self.assertGreater(model.query.weight.grad.abs().sum().item(), 0)


if __name__ == "__main__":
    unittest.main()
