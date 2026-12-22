# Route Atlas models

Chapters 5–12 of the [learner’s guide](LEARNERS_GUIDE.md) work through masking, node labels, walk probabilities, tensor shapes, losses and checkpoint selection. Chapters 26 and 27 provide runnable examples using both saved models.

Route Atlas fits compact CPU versions of SEAL and WalkPool. Both classify an undirected candidate pair using a one-hop subgraph of the same historical reference network. Their outputs are scores from a balanced fitting sample. They do not estimate current service or the prevalence of historical listings among all airport pairs.

## Interactive predictions

The trained models accept any two distinct airport IDs from the worldwide catalog. Neither model reads the historical lookup. The separate reveal endpoint queries 19,026 accepted zero-stop pairs in the original archive, with carrier names when available. The original test partition alone determines the benchmark. All other pairs are exploratory. Some may have been seen during training, even though any direct link is removed from each input graph.

## Shared graph input

The extractor sorts the two airport IDs, places them first and takes at most 22 of their neighbors by default. It retains shared neighbors first and alternates between the remaining neighbors of each endpoint. A fixed permutation of the airport IDs orders each group. The induced adjacency always omits the candidate edge in both directions. Node inputs include the natural logarithm of one plus the visible degree and of one plus the induced degree, both with the candidate removed. Both production models omit airport IDs, coordinates and names from their inputs. A separate [offline input experiment](evaluation.md) retrains these architectures with coordinates and elevation. See [the paper review](paper-scope.md) for the scope of discovery and sensitivity analysis.

The two roots have DRNL label 1. For each other node, compute shortest paths from each root while excluding the opposite root. A node unreachable from either root has label 0. For two finite distances, apply the formula from SEAL §4.1 and place labels of 16 or higher in the last category. Padded positions have their own mask. [SEAL paper](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf)

## SEAL

SEAL concatenates the DRNL one-hot vector and the two degree inputs. Its DGCNN uses four row-normalized graph convolution layers of widths 24, 24, 24 and 1, each with a hyperbolic tangent. SortPooling ranks nodes by the final scalar channel and retains up to 16 concatenated node embeddings, with zero padding. Two temporal convolutions with an intervening max pool and a final dense classifier produce one link logit. Route Atlas uses binary cross-entropy and omits the optional node2vec embeddings and external node attributes. [SEAL paper and DGCNN description](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf#page=6)

## WalkPool

WalkPool starts with the shared degree inputs and a constant for valid nodes. Residual message passing on the masked adjacency produces node embeddings. A single symmetric query-key attention score supplies the learned weights for both graph variants, including the hypothetical edge. Row-wise normalization gives transition probabilities on the edges of each variant. An isolated row contributes zero because no outgoing walk exists there.

The two variants add and omit the candidate edge for every example. For each walk length from 2 to 4, the model computes the sum of the two endpoint return probabilities and the sum of the transition probabilities between endpoints in each variant. It also computes the difference between the traces of the two transition-matrix powers. These features and the raw candidate attention score enter a two-hidden-layer classifier. Route Atlas retains the paper's mean squared error on sigmoid scores and uses one attention head, bounded one-hop subgraphs and compact local node representations. [WalkPool paper, §3](https://openreview.net/pdf?id=CCu6RcUMwK0)

## Training and evaluation

Run `python -m src.train --dataset all` with the project dependencies and the prepared data. Both models use AdamW, the same training rows, a fixed seed, batch size 128 and a learning rate of 0.002. Worldwide training stratifies a 15% validation subset within the fit rows and selects the best validation ROC AUC within 18 epochs. The worldwide reference graph contains no fit or test positive edges. USAir uses all training rows and a fixed 18 epochs on each of the ten published splits, preserving their 90/10 train/test protocol. Each USAir training candidate is removed from its own input even when present in the reference network. [Published split files](https://github.com/DaDaCheng/WalkPooling/tree/main/data)

Each run saves CPU weights, metrics and an ordered prediction record for every test pair under `artifacts/`. The paired checkpoints store the same run ID, graph digest and feature version. The evaluator reloads them through the serving interface before scoring. Classification metrics use the 0.50 threshold. The worldwide metrics include the full test set, a cohort within 1,500 km with both airports visible in the reference network, and a cohort with at least one isolated airport. The USAir summary reports mean and sample standard deviation of ROC AUC across the ten splits.

The warm latency benchmark samples 100 identical pairs for both models after ten warmups and uses a single PyTorch CPU thread. The per-model times cover the model forward pass and sigmoid. Whole prediction includes feature construction and both model calls. These figures exclude HTTP and browser overhead.
