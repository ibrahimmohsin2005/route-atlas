"""CPU subgraph models and the shared inference path for Route Atlas."""

from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from itertools import chain, islice, zip_longest
import json
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


MODEL_NAMES = ("seal", "walkpool")
FEATURE_VERSION = 1
DEFAULT_MAX_NODES = 24
MAX_DRNL_LABEL = 16


@dataclass(frozen=True)
class Subgraphs:
    adjacency: torch.Tensor
    mask: torch.Tensor
    degree: torch.Tensor
    drnl: torch.Tensor

    def __getitem__(self, index) -> "Subgraphs":
        return Subgraphs(
            self.adjacency[index], self.mask[index], self.degree[index], self.drnl[index]
        )

    def __len__(self) -> int:
        return len(self.mask)


def _distances(neighbors: list[list[int]], start: int, excluded: int) -> list[int]:
    distance = [-1] * len(neighbors)
    distance[start] = 0
    pending = deque([start])
    while pending:
        node = pending.popleft()
        for other in neighbors[node]:
            if other != excluded and distance[other] == -1:
                distance[other] = distance[node] + 1
                pending.append(other)
    return distance


def _drnl(neighbors: list[list[int]]) -> list[int]:
    from_first = _distances(neighbors, start=0, excluded=1)
    from_second = _distances(neighbors, start=1, excluded=0)
    labels = [1, 1]
    for first, second in zip(from_first[2:], from_second[2:]):
        if min(first, second) < 0:
            labels.append(0)
        else:
            half, remainder = divmod(first + second, 2)
            label = 1 + min(first, second) + half * (half + remainder - 1)
            labels.append(min(label, MAX_DRNL_LABEL))
    return labels


class ReferenceGraph:
    """Deterministic, bounded enclosing subgraphs of a frozen undirected graph."""

    def __init__(self, reference, node_ids=None, max_nodes: int = DEFAULT_MAX_NODES):
        if max_nodes < 4:
            raise ValueError("max_nodes must be at least 4")
        edges = sorted({tuple(sorted(map(int, edge))) for edge in reference})
        supplied_nodes = () if node_ids is None else node_ids
        self.node_ids = sorted(
            {node for edge in edges for node in edge} | set(map(int, supplied_nodes))
        )
        self.max_nodes = max_nodes
        self.edge_count = len(edges)
        self.digest = sha256(
            json.dumps([self.node_ids, edges], separators=(",", ":")).encode()
        ).hexdigest()
        self.neighbors = {node: set() for node in self.node_ids}
        for first, second in edges:
            if first == second:
                raise ValueError("A reference graph cannot contain self loops")
            self.neighbors[first].add(second)
            self.neighbors[second].add(first)
        shuffled = self.node_ids.copy()
        Random(42).shuffle(shuffled)
        self._rank = {node: rank for rank, node in enumerate(shuffled)}

    def _neighbors(self, node, removed):
        neighbors = self.neighbors[node]
        if removed is None:
            return neighbors
        first, second = removed
        if node == first:
            return neighbors - {second}
        if node == second:
            return neighbors - {first}
        return neighbors

    def enclosing_nodes(self, first: int, second: int, removed=None) -> list[int]:
        first_neighbors = self._neighbors(first, removed)
        second_neighbors = self._neighbors(second, removed)
        shared = first_neighbors & second_neighbors
        first_only = sorted(first_neighbors - shared - {second}, key=self._rank.__getitem__)
        second_only = sorted(second_neighbors - shared - {first}, key=self._rank.__getitem__)
        exclusive = chain.from_iterable(zip_longest(first_only, second_only))
        eligible = chain(
            sorted(shared, key=self._rank.__getitem__),
            (node for node in exclusive if node is not None),
        )
        return [first, second, *islice(eligible, self.max_nodes - 2)]

    def subgraphs(self, pairs, *, removed_edges=None) -> Subgraphs:
        """Extract both endpoints and their neighbors, with the target edge removed."""
        pairs = list(pairs)
        shape = (len(pairs), self.max_nodes)
        adjacency = np.zeros((*shape, self.max_nodes), dtype=np.bool_)
        mask = np.zeros(shape, dtype=np.bool_)
        degree = np.zeros((*shape, 2), dtype=np.float32)
        drnl = np.zeros(shape, dtype=np.int64)

        if removed_edges is None:
            removed_edges = [None] * len(pairs)
        for row, (pair, removed) in enumerate(zip(pairs, removed_edges, strict=True)):
            first, second = sorted(map(int, pair))
            if first == second:
                raise ValueError("A candidate needs two distinct airports")
            nodes = self.enclosing_nodes(first, second, removed)
            node_positions = {node: pos for pos, node in enumerate(nodes)}
            local_neighbors = []
            full_degrees = []

            for pos, node in enumerate(nodes):
                neighbors = self._neighbors(node, removed)
                inside = neighbors.intersection(node_positions)
                full_degree = len(neighbors)
                if pos < 2 and nodes[1 - pos] in inside:
                    inside.remove(nodes[1 - pos])
                    full_degree -= 1
                indices = [node_positions[neighbor] for neighbor in inside]
                adjacency[row, pos, indices] = True
                local_neighbors.append(indices)
                full_degrees.append(full_degree)

            size = len(nodes)
            mask[row, :size] = True
            degree[row, :size, 0] = np.log1p(full_degrees)
            degree[row, :size, 1] = np.log1p([len(inside) for inside in local_neighbors])
            drnl[row, :size] = _drnl(local_neighbors)

        return Subgraphs(*(torch.from_numpy(array) for array in (adjacency, mask, degree, drnl)))


def _message_passing_matrix(graph: Subgraphs) -> torch.Tensor:
    adjacency = graph.adjacency.float() + torch.diag_embed(graph.mask.float())
    return adjacency / adjacency.sum(dim=-1, keepdim=True).clamp_min(1)


class SEAL(nn.Module):
    """SEAL with DRNL and spatial graph convolutions followed by DGCNN SortPooling."""

    def __init__(self, max_nodes: int, hidden: int = 24):
        super().__init__()
        self.sort_nodes = min(max_nodes, 16)
        self.graph_layers = nn.ModuleList([
            nn.Linear(MAX_DRNL_LABEL + 1 + 2, hidden),
            nn.Linear(hidden, hidden),
            nn.Linear(hidden, hidden),
            nn.Linear(hidden, 1),
        ])
        self.node_projection = nn.Conv1d(hidden * 3 + 1, 16, kernel_size=1)
        self.sequence_projection = nn.Conv1d(16, 24, kernel_size=3, padding=1)
        self.classifier = nn.Sequential(
            nn.Linear(24 * (self.sort_nodes // 2), 32),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(32, 1),
        )

    def forward(self, graph: Subgraphs) -> torch.Tensor:
        propagation = _message_passing_matrix(graph)
        labels = F.one_hot(graph.drnl, num_classes=MAX_DRNL_LABEL + 1).float()
        hidden = torch.cat((labels, graph.degree), dim=-1)
        embeddings = []
        for layer in self.graph_layers:
            hidden = torch.tanh(layer(propagation @ hidden))
            embeddings.append(hidden)
        hidden = torch.cat(embeddings, dim=-1)

        ranks = hidden[..., -1].masked_fill(~graph.mask, -torch.inf)
        positions = ranks.argsort(dim=-1, descending=True, stable=True)[:, :self.sort_nodes]
        pooled = hidden.gather(1, positions.unsqueeze(-1).expand(-1, -1, hidden.size(-1)))
        pooled = pooled * graph.mask.gather(1, positions).unsqueeze(-1)
        sequence = self.node_projection(pooled.transpose(1, 2)).relu()
        sequence = F.max_pool1d(sequence, kernel_size=2)
        sequence = self.sequence_projection(sequence).relu()
        return self.classifier(sequence.flatten(start_dim=1)).squeeze(-1)


class WalkPool(nn.Module):
    """Learn edge attention on the masked graph and pool hypothetical walks."""

    def __init__(self, max_nodes: int, hidden: int = 24, walk_length: int = 4):
        super().__init__()
        self.walk_length = walk_length
        self.encode = nn.Linear(3, hidden)
        self.message_layers = nn.ModuleList([nn.Linear(hidden, hidden), nn.Linear(hidden, hidden)])
        self.query = nn.Linear(hidden, hidden // 2)
        self.key = nn.Linear(hidden, hidden // 2)
        self.attention_scale = self.query.out_features ** -0.5
        candidate = torch.zeros((max_nodes, max_nodes), dtype=torch.bool)
        candidate[0, 1] = candidate[1, 0] = True
        self.register_buffer("candidate", candidate, persistent=False)
        self.classifier = nn.Sequential(
            nn.Linear(1 + 5 * (walk_length - 1), 32),
            nn.LayerNorm(32),
            nn.GELU(),
            nn.Linear(32, 32),
            nn.GELU(),
            nn.Dropout(0.15),
            nn.Linear(32, 1),
        )

    @staticmethod
    def _transition(attention: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        logits = attention.masked_fill(~adjacency, -torch.inf)
        logits = logits.masked_fill(~adjacency.any(dim=-1, keepdim=True), 0)
        return logits.softmax(dim=-1) * adjacency

    def walk_features(self, graph: Subgraphs) -> torch.Tensor:
        propagation = _message_passing_matrix(graph)
        hidden = torch.cat((graph.mask.unsqueeze(-1), graph.degree), dim=-1)
        hidden = F.gelu(self.encode(hidden))
        for layer in self.message_layers:
            hidden = hidden + F.gelu(layer(propagation @ hidden))
        attention = self.query(hidden) @ self.key(hidden).transpose(-1, -2)
        attention = (attention + attention.transpose(-1, -2)) * (0.5 * self.attention_scale)
        has_target = graph.adjacency | self.candidate
        plus = self._transition(attention, has_target)
        minus = self._transition(attention, graph.adjacency)
        plus_power, minus_power = plus, minus

        features = [attention[:, 0, 1]]
        for _ in range(2, self.walk_length + 1):
            plus_power = plus_power @ plus
            minus_power = minus_power @ minus
            plus_diag = plus_power.diagonal(dim1=-2, dim2=-1)
            minus_diag = minus_power.diagonal(dim1=-2, dim2=-1)
            features.extend((
                plus_diag[:, :2].sum(dim=-1),
                minus_diag[:, :2].sum(dim=-1),
                plus_power[:, 0, 1] + plus_power[:, 1, 0],
                minus_power[:, 0, 1] + minus_power[:, 1, 0],
                (plus_diag - minus_diag).sum(dim=-1),
            ))
        return torch.stack(features, dim=-1)

    def forward(self, graph: Subgraphs) -> torch.Tensor:
        return self.classifier(self.walk_features(graph)).squeeze(-1)


def make_model(name: str, max_nodes: int = DEFAULT_MAX_NODES) -> nn.Module:
    return {"seal": SEAL, "walkpool": WalkPool}[name](max_nodes)


class Predictor:
    def __init__(self, graph: ReferenceGraph, models: dict[str, nn.Module], run_id: str):
        self.graph = graph
        self.models = {name: model.eval() for name, model in models.items()}
        self.run_id = run_id

    @torch.inference_mode()
    def predict(self, pairs, batch_size: int = 256, *, removed_edges=None) -> dict[str, list[float]]:
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        result = {name: [] for name in self.models}
        pairs = iter(pairs)
        removed_edges = None if removed_edges is None else iter(removed_edges)
        while batch := list(islice(pairs, batch_size)):
            removed = None if removed_edges is None else islice(removed_edges, len(batch))
            graphs = self.graph.subgraphs(batch, removed_edges=removed)
            for name, model in self.models.items():
                result[name].extend(model(graphs).sigmoid().tolist())
        if removed_edges is not None and next(removed_edges, ...) is not ...:
            raise ValueError("Each candidate must have exactly one removal entry")
        return result

    @torch.inference_mode()
    def predict_timed(self, first: int, second: int) -> dict[str, dict[str, float]]:
        graph = self.graph.subgraphs([(first, second)])
        return self._predict_subgraph_timed(graph)

    def _predict_subgraph_timed(self, graph: Subgraphs) -> dict[str, dict[str, float]]:
        result = {}
        for name, model in self.models.items():
            start = perf_counter()
            score = model(graph).sigmoid().item()
            result[name] = {"score": score, "inference_ms": (perf_counter() - start) * 1000}
        return result


def load_predictor(
    artifact_dir: str | Path, reference, node_ids=None, *, threads: int | None = 1
) -> Predictor:
    """Load the paired CPU models, checking the run and reference-graph identity."""
    if threads is not None:
        torch.set_num_threads(threads)
    directory = Path(artifact_dir)
    checkpoints = {
        name: torch.load(directory / f"{name}.pt", map_location="cpu", weights_only=True)
        for name in MODEL_NAMES
    }
    seal = checkpoints["seal"]
    graph = ReferenceGraph(
        reference, seal["node_ids"] if node_ids is None else node_ids, seal["max_nodes"]
    )
    models = {}
    for name, checkpoint in checkpoints.items():
        if (checkpoint["name"] != name
            or checkpoint["run_id"] != seal["run_id"]
            or checkpoint["max_nodes"] != graph.max_nodes
            or checkpoint["feature_version"] != FEATURE_VERSION
            or checkpoint["graph_digest"] != graph.digest):
            raise ValueError(f"Incompatible {name} checkpoint or reference graph")
        models[name] = make_model(name, graph.max_nodes)
        models[name].load_state_dict(checkpoint["state_dict"])
    return Predictor(graph, models, seal["run_id"])
