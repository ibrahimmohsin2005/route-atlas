# Route Atlas | A learner’s guide

**Ibrahim Mohsin · 24108162** and **Talha Zubair · 24108188**

How two graph neural networks recover missing flight connections, from the first airport record to the last pixel on Earth.

![Route discovery on the globe](screens/route-discovery.png)

Worldwide run `28beba1ffd1eaeea` · December 2026

## Start with one flight

Imagine hiding every record of the nonstop connection between Karachi and Muscat. You keep a smaller map of other routes. Could a model infer that a connection was missing? That is the question to keep in mind through this guide.

**Start the app.** On the configured computer, open a terminal in the project folder, run `npm run dev` and visit [the local globe](http://127.0.0.1:8000/). For a fresh checkout, follow the setup chapter first. Both inference and the globe work offline after setup.

1. Choose **Predict**. Search first for KHI and then MCT. Selecting the second airport scores the pair.
2. Before revealing anything, read the two predictions. Expect roughly 0.9924 from SEAL and 0.9885 from WalkPool. The dock rounds these values.
3. Choose **Explain**. Find a link with a positive impact. What should happen to the model score if you hide it?
4. Close the panel and choose **Reveal record**. The archive lists this pair. The original test split hid it from both models.
5. Choose **Discover**, search for KHI and set WalkPool to ten. Muscat appears first. Look at the next suggestion, Frankfurt, before revealing the records. It scores almost as highly, but the archive has no listing for it.

> The models learn patterns associated with historical listings. They cannot establish current service, passenger demand, route profitability or future schedules. A score of 0.99 can accompany a wrong answer.

### How to use this guide

Read the graph example with a pencil. Work through the two paper methods on that same graph. Use the evaluation chapters to see why a high benchmark score can coexist with disappointing recommendations. The closing labs use the actual Python service. You can run them without changing the saved checkpoints.

## What the model is learning

A **graph** consists of nodes and edges. A node here is an airport. An edge joins two different airports when the snapshot contains at least one zero-stop listing in either direction. A graph that ignores direction is called undirected.

| Word | Meaning here | Example |
| --- | --- | --- |
| Node | A catalog airport with a stable integer ID | Karachi is KHI, ID 2206 |
| Candidate | The pair being queried | KHI and MCT |
| Neighbor | Another airport joined by one visible edge | A shared neighbor connects to both endpoints |
| Degree | Number of distinct visible neighbors | KHI has 20 reference neighbors |
| Label | The answer used to train or evaluate | 1 for listed, 0 for archive-unlisted |
| Feature | A number the network can inspect | The logarithm of one plus degree |
| Parameter | A learned value stored in a checkpoint | A weight in a graph layer |
| Score | A model’s output on a scale from 0 to 1 | 0.9885 for WalkPool on KHI–MCT |

### From a score to a decision

A classifier first produces a real number called a **logit**. The sigmoid function converts logit z into `1 / (1 + exp(−z))`. A logit of zero gives 0.5. A logit of about 2.20 gives 0.90. The fixed decision rule predicts a listing for scores at or above 0.50.

**Classification** asks for one decision. **Ranking** orders many candidates by score. A model can rank some true links above most other pairs while still returning false positives near the top. The globe lets you test both uses.

### Why one shared task matters

Both models receive the same candidate pairs and underlying reference connections. Each builds a different representation of that evidence. Holding the task and data constant makes the architectural comparison easier to interpret. Differences in loss functions, representation and optimization remain part of the comparison.

## Read the papers critically

Start with the research question, then identify what the authors feed into the model and what they measure. Look up the exact variant behind a number before using it in a presentation.

### Zhang and Chen · NeurIPS 2018

[Link Prediction Based on Graph Neural Networks](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf) asks whether a neural network can learn a link heuristic from the small graph surrounding a proposed connection. SEAL stands for learning from Subgraphs, Embeddings and Attributes for Link prediction.

Section 3 explains why nearby structure can approximate certain heuristics whose distant contributions decay sufficiently fast under the paper’s assumptions. That theory motivates locality. It gives no guarantee that our one-hop, 24-node limit preserves every useful signal. Sections 4.1 and 4.2 explain the distance labels and optional node features. Compare the structure-only and embedding variants in Tables 1 and 2.

### Pan, Shi and Dokmanić · ICLR 2022

[Neural Link Prediction with Walk Pooling](https://openreview.net/forum?id=CCu6RcUMwK0) asks how a pooling operation can preserve information about paths and loops. WalkPool learns how likely a walker is to follow each edge, then studies how the walk changes when the proposed link is inserted. Section 3 and Equation 4 describe these features. Table 2 varies the initial node information. Appendix B removes groups of walk features.

| Question | SEAL | WalkPool |
| --- | --- | --- |
| What describes the candidate? | Positions relative to both endpoints | Changes in learned walk patterns |
| How is evidence pooled? | Sort node representations and classify | Summarize endpoint and graph walk statistics |
| What can be lost locally? | Important nodes outside the sample or retained order | Longer walks and evidence outside the sample |

> Our compact implementations were trained from scratch. Discovery, the map, neighbor removal and the worldwide experiments are project contributions. Neither paper reports the Karachi example.

## How the raw data becomes a network

The worldwide input is the [OpenFlights archive distributed on Kaggle](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets). The code reads `airports_mod.dat`, `Final_airlines` and `routes.dat` from `data/raw/airports.zip`. One raw row describes a carrier’s route listing. Several carriers can describe one airport pair.

### Follow the accounting

| Step in `src/prepare.py` | Rows left |
| --- | ---: |
| Read all route records | 67,663 |
| Exclude 11 records with stops | 67,652 |
| Exclude 453 records with unresolved endpoints | 67,199 |
| Exclude one self-link | 67,198 |
| Merge 48,172 repeated or reversed listings | 19,026 |

The parser repairs four city names containing unquoted commas. It uses valid numeric airport IDs first and falls back to an unambiguous airport code, recovering eight endpoints. It sorts the two IDs so that KHI–MCT and MCT–KHI map to the same key. Carrier names stay in the historical lookup. The final 3,283 airports each occur in at least one accepted listing.

### What a zero really means

An unlisted label means the source contains no qualifying record. Missing data and a genuinely absent service can look identical. The [OpenFlights data notes](https://openflights.org/data.php) describe the age and coverage of the underlying data. The learning task is retrospective.

### Where the other data goes

The exporter matches nearby [OurAirports](https://ourairports.com/data/) entries for display names, coordinates and runways. NASA imagery supplies the Earth textures. EOX tiles supply online airport views. The live models never receive the pixels or runway fields. The separate attribute experiment uses coordinates and elevation from the archived airport file.

## Keep the answers out of the graph

If the model sees a line connecting the two airports it is supposed to classify, the answer is already on the map. **Leakage** means giving the learner information that would be unavailable for the intended prediction. Route Atlas separates the visible network from the examples used to learn and assess its predictions.

![Worldwide split of historical listings and sampled negatives](figures/split.svg)

### Three roles for historical links

1. **Reference** gives the model 11,416 visible connections to explore. It stays frozen throughout worldwide training and testing.
2. **Training partition** contains 3,805 further listings and 3,805 sampled unlisted pairs. Its stratified 85/15 split gives 6,468 fitting examples and 1,142 validation examples. Stratifying preserves the class balance.
3. **Final test** contains 3,805 other listings and 3,805 other unlisted pairs. These 7,610 rows supply the original worldwide headline metrics.

Seed 42 fixes the shuffling and negative sampling. A negative is a random pair of eligible airports absent from the entire cleaned set. Sampling rejects duplicates. The two labeled partitions are disjoint, including reversed pairs.

### The candidate still gets masked

A user can ask about a reference route such as Karachi–Dubai. In this case the extractor removes the candidate from both directions of the adjacency and subtracts it from the two visible degrees. KHI and DXB have reference degrees 20 and 112. Their masked degrees are 19 and 111. A training pair can still be familiar to the fitted model, which is why the app labels such queries exploratory.

## Draw the input by hand

Use four fictional airports A, B, C and D. Ask about A–B. After hiding that edge, the visible links are A–C, B–C and A–D. A one-hop neighborhood contains each endpoint and every node directly connected to either one.

![A four-airport graph and its masked adjacency matrix](figures/toy.svg)

An **adjacency matrix** puts a 1 at row i, column j when i and j are neighbors. It is symmetric here. Row sums give degrees 2, 1, 2 and 1. A and B have exactly one shared neighbor, C.

### What actually enters the batch

- The extractor sorts the root IDs. Shared neighbors come first, then exclusive neighbors alternate between the two sides. A fixed shuffled priority makes the order reproducible. The cap is 22 neighbors plus the two roots.
- An **induced subgraph** retains all visible edges among those selected nodes. Two neighbors may also connect to each other. The graph includes these links.
- For each node the model gets `log(1 + visible degree)` and `log(1 + local degree)`. A hub can have 100 visible connections and only 8 inside the sample. The logarithm compresses large counts.
- With four real nodes and a cap of 24, twenty positions are padding. The validity mask keeps fake positions from becoming extra airports.

> Check yourself. Removing A–C leaves no shared neighbor. D is still visible from A. Would it make sense to keep the old degree features after removing A–C? Both endpoint degrees of the removed edge must be recomputed.

## SEAL gives every node a role

Suppose every airport ID were replaced by a random number. The model should still recognize the pattern “this node connects to both ends.” Double-Radius Node Labeling, or DRNL, gives nodes roles based on their distances from the two roots.

### Label the four-airport example

The two endpoints always get label 1. For each other node, measure its shortest path from A while excluding B. Repeat from B while excluding A. Excluding the opposite root prevents a path through that root from making a node appear close to both sides.

| Node | From A without B | From B without A | DRNL label |
| --- | ---: | ---: | ---: |
| A or B | Root | Root | 1 |
| C | 1 | 1 | 2 |
| D | 1 | Unreachable | 0 |

For finite distances x and y, let `h = floor((x + y) / 2)` and let r be the remainder after dividing their sum by 2. The implementation computes the following label and caps it at 16.

`label = 1 + min(x, y) + h × (h + r − 1)`

For distances 1 and 2, h is 1 and r is 1, giving 3. Switching the roots produces the same result. If either distance is unreachable, the label is 0. The symbols are categories. Label 6 does not mean an airport is three times as important as label 2.

### Turning categories into inputs

A one-hot encoding gives one position to each possible label from 0 through 16. Exactly one of those 17 entries is 1. Two degree features bring the total to 19 features per node. With 128 examples, the input has shape `128 × 24 × 19`. A separate Boolean tensor identifies valid positions. Label 0 can describe a real airport.

**Read the implementation** in `src/models.py`, especially `_distances`, `_drnl` and `SEAL.forward`.

## SEAL turns node data into a score

A graph convolution lets a node update its representation using information from neighboring nodes. Repeating it lets signals pass across several edges inside the extracted graph.

### One update with real numbers

Give A, B, C and D a single feature equal to their degree, just for this example. Add a self-connection to every valid node for message passing. At A the incoming values are its own 2, C’s 2 and D’s 1. Their mean is 5/3. At B the mean is (1 + 2) / 2. A learned linear layer mixes feature channels and a nonlinear function, tanh, changes the result.

The real model uses the 19 inputs described on the previous page. It normalizes each adjacency row after adding self-connections. The target stays masked. An update can mix information across the sample, but it cannot reach excluded nodes.

| Stage in the compact DGCNN | Shape for one example |
| --- | --- |
| Four graph layers, with tanh | 24 nodes with 24, 24, 24 and 1 channels |
| Concatenate the four outputs | 24 × 73 |
| Sort by final scalar channel, keep up to 16 valid nodes | 16 × 73, padded with zeros |
| Project channels, apply ReLU and max-pool adjacent positions | 16 channels × 8 positions |
| Width-three sequence convolution and ReLU | 24 channels × 8 positions |
| Flatten, then use a dense layer and dropout during training | 192 → 32 → 1 logit |

### Why sort?

A dense classifier expects a fixed number of inputs. SortPooling gives it a learned ordering and a fixed length. The ordering is based on a hidden channel. It is unrelated to geographic distance. The final sigmoid converts the logit to the displayed score.

> There are two separate caps. The extractor selects up to 24 nodes. SortPooling retains 16 representations after message passing. A node dropped at the second step may already have influenced its neighbors.

## WalkPool follows possible paths

Imagine a walker standing at A. At each step it chooses a neighboring node. A **walk** may revisit a node or reuse an edge. A two-step walk A → C → A tells us something different from A → C → B.

### Start with equal weights

For the four-node example, the first step from A goes to C or D with equal chance. From C the walker can choose A or B. The probability of the two-step walk A → C → B is 1/2 × 1/2 = 1/4. D connects only to A, so A → D → A contributes 1/2 to the return probability. Adding A → C → A gives a total return probability of 3/4.

![The same toy graph with and without the candidate edge](figures/walk.svg)

Now add A–B. A can go to B, C or D. There is one two-step way to end at B, via C, with probability 1/3 × 1/2 = 1/6. The new direct edge lets a walk reach B in **one** step. It also changes how the probabilities are distributed at later steps. The new triangle permits three-step returns.

### Why multiply a matrix?

Let P[i,j] be the probability of moving from i to j in one step. Entry (A,B) of P² sums P[A,k] × P[k,B] over each possible intermediate k. This is exactly the multiplication and addition above. The diagonal of P² holds return probabilities. Their sum, the **trace**, describes returns across the graph.

> The arithmetic above uses equal weights for teaching. The trained model learns unequal weights. Its walks describe the algorithm’s representation of the network. They are unrelated to itineraries actually flown by passengers.

## What WalkPool learns

A learned transition matrix gives the model control over which edges receive weight. Read `WalkPool.walk_features` in `src/models.py` alongside Equation 4 of the paper.

1. **Encode.** A valid-node indicator and two degree features feed a 24-channel representation. Two residual layers add learned neighbor updates to the existing representation. GELU supplies the nonlinearity.
2. **Compare nodes.** Learned linear maps turn each representation into a query and a key. A scaled dot product measures compatibility. Averaging both directions makes the raw attention symmetric.
3. **Form two graphs.** Use the same attention values in a graph with the target inserted and one with it absent. Mask nonedges, then apply a softmax in each row. An isolated node receives a zero row. Transition probabilities can differ by direction because rows have different normalizers.
4. **Pool.** For each length from two through four, multiply the transition matrices to get the corresponding walk probabilities. Keep only the summaries below.

| Signals for one length | How many |
| --- | ---: |
| Sum of the two endpoint return probabilities, with and without the target | 2 |
| Sum of the two cross-endpoint probabilities, with and without the target | 2 |
| Trace with the target minus trace without it | 1 |

Three lengths give 15 values. Adding the raw attention score for the candidate gives **16 classifier inputs**. Two hidden layers of width 32, layer normalization after the first linear layer, GELU activations and training-time dropout lead to one logit.

### Does inserting the edge reveal the answer?

Every candidate gets both hypothetical states, whether its label is 1 or 0. The network sees what would change under that intervention. The historical answer is available only to the training loss, evaluator or reveal operation. A raw attention score also has no direct interpretation as the final prediction.

## How a training step works

Training turns labeled examples into weights. Inference reuses those weights. A click on the globe never runs an optimizer.

### Follow one minibatch

1. Pick up to 128 fitting rows in the epoch’s shuffled order. Each row contains two IDs and the label. Extract each bounded graph once for reuse across training.
2. Run a **forward pass**. The selected model transforms the graph tensors into one logit per row.
3. Calculate a **loss** for the mismatch between each prediction and its label. Average across the batch.
4. Clear old gradients. **Backpropagation** applies the chain rule to find how changing each parameter would affect the loss. PyTorch records the operations needed for this calculation.
5. **AdamW** updates the weights. It tracks moving averages of gradients and squared gradients to adapt update sizes, and separately shrinks weights through weight decay. Repeat with the next batch.

### Why there are two losses

Let y be 0 or 1 and s the sigmoid score. SEAL uses binary cross-entropy computed directly from logits for numerical stability. WalkPool uses mean squared error on the sigmoid scores, following the loss choice in its paper.

| One example | SEAL loss | WalkPool loss |
| --- | ---: | ---: |
| y = 1, s = 0.90 | −ln(0.90) = 0.105 | (1 − 0.90)² = 0.01 |
| y = 1, s = 0.10 | −ln(0.10) = 2.303 | (1 − 0.10)² = 0.81 |
| y = 0, s = 0.90 | −ln(0.10) = 2.303 | (0 − 0.90)² = 0.81 |

The two objectives have different scales. Comparing their raw losses to choose a winner would be misleading. We score both models on the same held-out rows with common metrics.

> Try it. For y = 0 and s = 0.20, the losses are about 0.223 and 0.04. The gradient with respect to the logit is s − y for cross-entropy and 2(s − y)s(1 − s) for squared error on the sigmoid.

## From training to a saved model

An **epoch** visits every fitting example once. With 6,468 examples and 128 rows per batch, one worldwide epoch takes 51 optimizer steps. The last batch contains 68 examples. A validation pass uses no gradients and disables dropout.

| Training choice | SEAL | WalkPool |
| --- | ---: | ---: |
| Initial seed | 42 | 42 |
| Learning rate and weight decay | 0.002 and 0.0001 | 0.002 and 0.0001 |
| Maximum epochs | 18 | 18 |
| Best validation epoch | 3 | 6 |
| Validation ROC-AUC at the best epoch | 0.9663 | 0.9783 |
| Epochs actually run | 8 | 11 |
| Measured fitting loop | 1.39 s | 3.13 s |

### The best epoch can be earlier than the last

The trainer copies the weights whenever validation ROC-AUC strictly improves. After five epochs without improvement it stops. This is early stopping. For SEAL the best weights came from epoch 3 even though the loop ran through epoch 8. A validation decision changes the chosen weights. The test labels play no role in that decision.

### What goes into a checkpoint

Each `.pt` file contains learned tensors and identifying metadata, including the model name, run ID, feature version, node IDs, graph digest and maximum node count. Architecture code creates a network of the right shape. The saved state supplies the learned numbers. The graph itself comes from the matching catalog.

The training script reloads the two saved models before scoring the test rows. The serving loader checks their identities against the reference graph. The staged app also checks a manifest of file hashes. These checks catch accidental mixing of artifacts from different runs.

**Find the evidence** in `src/train.py`, `artifacts/world/metrics.json`, `predictions.json` in that directory and `artifacts/release/space/release.json`. The run ID used throughout this edition is `28beba1ffd1eaeea`.

## Two experiments answer different questions

### USAir compares with published work

The small USAir benchmark contains 332 nodes and 2,126 undirected links. We use ten shared split files from the [WalkPooling repository](https://github.com/DaDaCheng/WalkPooling/tree/df01cfc293e429d09ad51f83bc831f3ca9ff098c/data/splitted). Each split supplies 1,914 observed positives and 212 held-out positives with equal negative counts. Unlike the worldwide protocol, the observed training positives also form the reference graph. Each candidate is still removed from its own input.

Our USAir runs train for 18 epochs on the full training partition. The paper variants and project runs below use ROC-AUC expressed as a percentage, with standard deviation across splits.

| USAir variant | Mean ± standard deviation |
| --- | ---: |
| SEAL structure-only, paper Table 1 | 96.62 ± 0.72 |
| SEAL with node2vec, paper Table 2 | 97.09 ± 0.70 |
| **Route Atlas compact SEAL** | **97.04 ± 0.54** |
| WalkPool with constant inputs, paper Table 2 | 98.52 ± 0.50 |
| WalkPool with distance labels, paper Table 2 | 98.68 ± 0.48 |
| **Route Atlas compact WalkPool** | **98.13 ± 0.44** |

Our SEAL uses structural labels and degrees, omitting optional node2vec embeddings. Our WalkPool uses degree information, a single attention head and short walks. Both use capped one-hop subgraphs. Similar numbers do not establish exact reproduction. Several choices change together, so one gap cannot establish which design choice caused it.

### Worldwide evaluates the interactive task

The globe uses two separate worldwide checkpoints. Its larger network has different node IDs and a different split protocol. The USAir model files are evidence for the paper comparison. Feeding a worldwide pair into one of those smaller models would mix datasets.

**Sources** · [SEAL Tables 1 and 2](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf#page=8) · [WalkPool Table 2](https://openreview.net/pdf/ad031c5e836c55357e2f13cdb18fa502a7eecc80.pdf#page=9) · `artifacts/usair-summary.json`

## Count the mistakes first

For every held-out pair the classifier makes a binary decision at 0.50. Compare each decision to the archive. A **positive** means a listing exists in the snapshot.

| What happened on 7,610 test pairs | SEAL | WalkPool |
| --- | ---: | ---: |
| True positive · recovered listing | 3,341 | 3,412 |
| False positive · incorrectly predicted a listing | 181 | 139 |
| True negative · correctly predicted no listing | 3,624 | 3,666 |
| False negative · missed listing | 464 | 393 |

### Rebuild the metrics from the counts

- **Accuracy** asks how many verdicts matched the labels. WalkPool gets (3,412 + 3,666) / 7,610 = **93.01%**. SEAL gets **91.52%**.
- **Precision** asks how many predicted listings were correct. WalkPool gets 3,412 / (3,412 + 139) = **96.09%**.
- **Recall** asks how many actual listings were found. WalkPool gets 3,412 / (3,412 + 393) = **89.67%**.
- **F1** is the harmonic mean, `2 × precision × recall / (precision + recall)`. WalkPool gets **0.9277** and SEAL gets **0.9120**.

### A useful sanity check

Always predicting a listing would find all 3,805 positives while also producing 3,805 false positives. That gives 100% recall, 50% precision and 50% accuracy. A single high metric can conceal an unhelpful classifier.

> WalkPool makes 42 fewer false positives and 71 fewer false negatives. The sum is 113 fewer errors on these pairs. In `metrics.json` the confusion matrix is indexed by actual class first and predicted class second, with the negative class at index zero.

The score cutoff is a decision rule. Raising it generally reduces the number of positive predictions. A team that especially wants to avoid false suggestions should choose a threshold on validation data, then evaluate it on untouched examples.

## Ranking quality and calibration

### ROC-AUC measures ordering

Pick one listed pair and one unlisted pair uniformly from the test set. ROC-AUC is the chance the listed pair scores higher, counting a tie as half a success. For a tiny example, give two listings 0.9 and 0.4 and two unlisted pairs 0.6 and 0.1. The four cross-class comparisons yield three wins, so AUC is 0.75.

**Average precision (AP)** walks down the score ranking and weights precision by the increase in recall. In the same example, the two hits come at positions 1 and 3. With unique scores, AP is (1 + 2/3) / 2 = 0.833. The real evaluator handles tied scores in groups.

| Balanced worldwide test | SEAL | WalkPool |
| --- | ---: | ---: |
| ROC-AUC | 0.9674 | 0.9813 |
| Average precision | 0.9703 | 0.9819 |
| Brier score, lower is better | 0.0663 | 0.0526 |

### Calibration asks about the score itself

Group the scores into bins. Compare the average score to the observed share of listings in each bin. Among 3,014 SEAL test examples scoring at least 0.90, the average score was 0.9794 and the observed fraction was 0.9721. This is one bin under a particular sampling scheme.

The **Brier score** averages (score − label)². A constant prediction of 0.5 gives 0.25. The Brier score reflects both probability accuracy and the ability to separate classes. Reliability bins help identify calibration errors that a single average can hide.

### Why a high score can mislead

The training and test samples are half listed. Across 3,283 airports there are 3,283 × 3,282 / 2 = 5,387,403 distinct pairs. Only 19,026, about 0.35%, appear in the cleaned archive. Discovery uses yet another candidate population. The model score ranks candidates usefully, but treating it as a real-world probability would ignore the change in class balance.

## When easy negatives disappear

Randomly pairing distant airports can create many easy examples. To test discrimination among more plausible alternatives, the supplementary study selects pairs with a shared neighbor. Within distance and degree bands it draws equal numbers of listed and unlisted test pairs. The resulting matched subset has 108 of each class.

![Original and matched ROC-AUC for SEAL, WalkPool and a fitted baseline](figures/difficulty.svg)

### Why compare against something simple?

Five local heuristics provide transparent benchmarks. For endpoints with neighbor sets U and V, **common neighbors** counts the intersection. **Jaccard** divides this count by the union size. **Preferential attachment** multiplies the endpoint degrees. **Adamic–Adar** sums 1/ln(degree) over shared neighbors. **Resource allocation** sums 1/degree. The latter two give less weight to a common hub.

Resource allocation was the strongest individual heuristic on the full test with AUC 0.9056. A logistic regression baseline combines all five standardized features. Its scaler and coefficients use only the 6,468 fitting rows. SEAL’s paper uses an eight-heuristic ensemble. Our smaller version uses five local features.

### What changed?

On the matched subset the logistic baseline reached 0.7305, beating SEAL’s 0.6583. WalkPool reached 0.8221. The matched subset is small and selected from the original test rows. It tests a harder question without retraining the original models. Treat the result as a diagnostic on these rows.

**Another failure mode** occurs when one endpoint has no visible edges. Among 321 positive test pairs with an isolated endpoint, SEAL found only 20 and WalkPool found 119. Missing graph evidence matters even when global averages look strong.

## How much can we trust the result?

### Repeat the training

Seeds 42, 43 and 44 change initialization, minibatch ordering and the stratified validation selection. All three runs use the same worldwide reference graph and final test rows. A standard deviation describes the spread of those three measurements.

| Worldwide ROC-AUC | SEAL | WalkPool |
| --- | ---: | ---: |
| Seed 42 | 0.9674 | 0.9813 |
| Seed 43 | 0.9799 | 0.9813 |
| Seed 44 | 0.9692 | 0.9818 |
| Mean ± sample standard deviation | 0.9722 ± 0.0068 | 0.9814 ± 0.0003 |

WalkPool varied less across these runs. Three seeds provide limited evidence about other training runs. Changing the worldwide graph split could produce different results.

### Resample the test set

The evaluator resamples listed and unlisted test rows separately, with replacement, 1,000 times. It uses the same sampled rows for both models and recomputes ROC-AUC and AP. The middle 95% of AUC estimates for the original checkpoints span **0.9638–0.9706** for SEAL and **0.9786–0.9835** for WalkPool.

This bootstrap holds the learned weights fixed. Many rows share airports, so treating rows as independent can make intervals too narrow. The calculation cannot capture omissions in the archive or variation in future schedules.

### Compare cost as well as quality

| Original checkpoints · Apple M5, one CPU thread | SEAL | WalkPool |
| --- | ---: | ---: |
| Trainable parameters | 10,274 | 3,593 |
| Checkpoint bytes, including metadata | 56,241 | 30,597 |
| Median / p95 forward pass plus sigmoid, ms | 0.074 / 0.081 | 0.128 / 0.138 |

Ten warmups preceded 100 timed pairs. Both models plus feature extraction took a median 0.248 ms per pair. Matrix powers can make a smaller model slower. Browser rendering, queueing, HTTP and ranking thousands of destinations take additional time.

## Change one part of the experiment

An **ablation** removes a component and measures what changes after retraining. A **sensitivity test** changes the input of an already trained model. They answer different questions.

### Which walk features help?

For each variant we remove one group at every walk length and retrain. The candidate attention score remains. Full WalkPool reaches 0.9813 worldwide ROC-AUC. Removing node return features gives 0.9804, removing cross-endpoint features gives 0.9797 and removing graph trace differences gives 0.9817.

The last result is slightly higher. One training seed cannot establish that the feature is harmful. Removing inputs changes the first classifier layer and its initialization. Repeat the ablations across seeds and splits before drawing a strong conclusion.

### Could location help?

Both papers allow node attributes. We encoded latitude and longitude as a point on a unit sphere and divided airport elevation in feet by 10,000. Spherical coordinates avoid an artificial discontinuity between longitudes 179° and −179°. We retrained each architecture with four extra channels and evaluated the same pairs.

| ROC-AUC | SEAL | WalkPool |
| --- | ---: | ---: |
| Original structural features | 0.9674 | 0.9813 |
| Plus position and elevation | 0.9838 | 0.9918 |
| Hard matched subset, original | 0.6583 | 0.8221 |
| Hard matched subset, plus attributes | 0.7561 | 0.8290 |

These are single-seed retrospective experiments. The current UI uses the original structural checkpoints. The experiment tests location and elevation together. It cannot isolate the effect of elevation or establish a socioeconomic explanation.

### What happens outside the training labels?

We removed every training and validation pair touching the United States. The remaining pool had 5,614 rows. On 2,067 U.S.-incident test pairs, SEAL moved from 0.9710 to 0.9759 and WalkPool from 0.9864 to 0.9860. U.S. reference edges remained visible. This **transductive** test hides labels for familiar nodes. It cannot establish performance on entirely new airports.

## Discover destinations from Karachi

In **Discover**, the user supplies a single airport. The service creates one pair per eligible destination. It scores the pairs in batches using the unchanged checkpoints, sorts each model’s scores from highest to lowest and breaks exact ties by ascending destination ID.

### Count the candidates

Karachi has 20 visible neighbors. Six additional airport pairs touching Karachi belong to the complete training partition, including validation. Excluding those and Karachi itself leaves **3,283 − 20 − 6 − 1 = 3,256** eligible destinations. The scoring step does not consult the archive.

| Rank | WalkPool destination | Score | After reveal |
| ---: | --- | ---: | --- |
| 1 | MCT · Muscat | 0.9885 | Listed |
| 2 | FRA · Frankfurt | 0.9866 | Unlisted |
| 3 | LHR · London Heathrow | 0.9865 | Listed |
| 4 | AUH · Abu Dhabi | 0.9865 | Listed |
| 5 | BKK · Bangkok | 0.9850 | Listed |
| 6 | BAH · Bahrain | 0.9835 | Listed |
| 7 | MUC · Munich | 0.9828 | Unlisted |
| 8 | CAI · Cairo | 0.9822 | Unlisted |
| 9 | KWI · Kuwait | 0.9816 | Unlisted |
| 10 | AMS · Amsterdam | 0.9809 | Unlisted |

The display rounds scores. The service sorts the full-precision values. The top 20 for each model are returned together so that the slider and model switch work immediately. A bounded cache holds rankings for up to 32 origins. A separate request checks which suggestions match the archive.

> Why is Dubai absent? The reference graph already contains KHI–DXB. Its omission from discovery is intentional. **Predict** can still evaluate that pair with the direct edge hidden.

## Grade a ranked list

A model can recover five useful routes and still miss seven. The two most useful fractions depend on what we care about.

### One origin

Karachi has 12 hidden listings. WalkPool recovers five in the first ten suggestions. **Precision@10** is 5 / 10 = 50%. **Recall@10** is 5 / 12 = 41.7%. SEAL recovers three, giving 30% precision and 25% recall. Both rank Muscat first, so both receive reciprocal rank 1.

If the first true listing appeared at rank four, its reciprocal rank would be 1/4. The first hit uses the complete candidate ranking. The interface shows a dash for recall when there are no hidden positives.

### Many origins

The supplementary evaluator samples 48 origins with at least one hidden positive, using seed 42. It scores 156,454 ordered candidates. An airport pair may be queried in both directions by different origins. Each origin contributes equally to the mean.

| Macro average | SEAL | WalkPool |
| --- | ---: | ---: |
| Precision@5 | 15.0% | 15.0% |
| Recall@5 | 22.1% | 26.0% |
| Precision@10 | 12.5% | 12.7% |
| Recall@10 | 30.7% | 40.1% |
| Precision@20 | 9.2% | 9.5% |
| Recall@20 | 33.7% | 46.6% |
| Mean reciprocal rank (MRR) | 0.2929 | 0.3553 |

A longer list gives the model more chances to recover a listing. Each additional suggestion can dilute precision. MRR emphasizes how quickly the first useful result appears. It says little about the rest of the list.

**Interpretation.** Karachi’s 50% is a particularly strong example. The sampled average is 12.7% for WalkPool. The sample excludes origins with no hidden positives, so these averages should not be generalized to all 3,283 airports.

## Explain a prediction by changing the input

For a candidate, the app shows the actual bounded graph used to score it. The service takes every visible undirected edge in that input, hides it in both directions, rebuilds the candidate’s neighborhood and runs the two frozen models again.

![One highlighted edge in the Karachi–Muscat sensitivity view](screens/route-explain.png)

**Impact = original score − score with one edge hidden.** A positive value means the edge supported the original score. A negative value means removing it raised the score. The panel sorts by absolute impact for the model you selected.

For KHI–MCT the graph has 24 nodes, ten shared neighbors and 89 visible edges. SEAL starts at 0.992416. Removing KHI–BOM gives about 0.991000, a difference of +0.001416. WalkPool starts at 0.988518. Removing KHI–TUK gives about 0.989799, a difference of −0.001280.

Every test starts from the same original graph. Rebuilding can change which neighbors fit under the cap, the degree inputs and the distance labels. Effects can interact. Adding them will not recover the model score. A pair with no visible edges has nothing to remove.

> WalkPool internally compares two states of the **target**. Explain hides one **neighboring** link, then reruns the entire model. Neither procedure identifies why an airline chose to serve a city.

## Investigate a disagreement

Try Islamabad (ISB, 2223) and Bandar Seri Begawan (BWN, 3272). This is one of the held-out pairs. The reference degrees are 23 and 8. The bounded input has 24 airports, 66 visible links and no shared neighbor.

| Observation | SEAL | WalkPool |
| --- | ---: | ---: |
| Original score | 0.9213 | 0.1044 |
| Verdict | Listed | Unlisted |
| Largest absolute impact | IST–SIN | BKI–BWN |
| Score after removing that link | 0.7952 | 0.1848 |
| Original minus changed score | +0.1261 | −0.0803 |

**Reveal** returns no listing. WalkPool gets this case right. Removing either model’s most influential edge still leaves its score on the same side of the threshold.

### Connect the output to the methods

The lack of a shared neighbor means there is no two-step walk from ISB to BWN in the masked graph. The actual WalkPool cross-endpoint feature at length two is zero. At length three the masked sum across both directions is about 0.0789. A longer path can exist even when the two endpoints share no immediate neighbor.

SEAL can use degree patterns and longer connections within the selected sample. Hiding Istanbul–Singapore changes its score noticeably. This is evidence of sensitivity to a connection inside the graph. It cannot establish that one feature fully explains the verdict.

### Put the example in context

There are 383 disagreements on the balanced test. WalkPool is correct in 248 and SEAL in 135. They agree on 6,830 correct decisions and 397 mistakes. Looking only at disagreements would hide those shared errors.

> A good presentation question is “What could convince us that the result generalizes?” An independent graph split, more seeds, a geographically disjoint network or a later dated snapshot would each address a different uncertainty.

## Follow a request through the app

The root launcher starts Vite on port 8000 and a local Gradio service on 7860. Vite forwards requests under `/space`. The compiled single-port version serves the same UI and Gradio app from one Python process.

![Browser, local API, model and historical record paths](figures/runtime.svg)

| Gradio operation | Input | Response and purpose |
| --- | --- | --- |
| `/pairs` | None | Airports, test pairs, disagreements, run and metrics |
| `/compare` | Two IDs | Both scores, verdicts, timings and shared neighbors |
| `/reveal` | Two IDs | Historical listing and available carriers |
| `/discover` | Origin ID | Candidate count and each model’s top 20 |
| `/recover` | Origin ID | Listed flags, total hidden count and first hit per model |
| `/explain` | Two IDs | Selected nodes, shared nodes and per-edge score changes |

The ordinary pair form lives at [the Gradio page](http://127.0.0.1:8000/space/). The Three.js app exposes the full interaction set. `web/src/api.ts` uses the Gradio client in the local demo. The separate FastAPI development server provides analogous JSON endpoints under `/api`. The REST catalog uses GET. The other operations use POST with integer fields `a` and, for pair operations, `b`.

The client validates the run ID and requested pair or origin. It cancels superseded work and ignores late results. A ten-second delay shows a slow-service notice where supported. A 45-second timeout lets the user retry. Separate record calls keep the answer off the prediction screen until reveal. They provide an interaction boundary, not access control.

## How the globe works

A globe is a convenient way to select graph nodes. The graphics and neural networks use separate coordinate systems. The graph uses integer IDs. The renderer needs geographic positions.

### Put an airport on a sphere

Convert latitude φ and longitude λ to radians. The unit-sphere point is `(cos φ cos λ, sin φ, −cos φ sin λ)`. At latitude 0° and longitude 0° the point is (1, 0, 0). The negative sign matches the Earth texture orientation. A quaternion stores the rotation. The same rotation projects the airports and the globe surface.

**Three.js and React Three Fiber** render a textured WebGL sphere with an orthographic camera. Shaders blend NASA daytime terrain, night lights, clouds and a thin atmospheric glow. These are visual layers. The rendered lighting is artistic and does not represent live sunlight.

### Draw and pick routes

The route builder follows a great circle, lifting its interior above the surface while keeping the endpoints on Earth. It samples the curve and projects it into SVG. Parts behind the sphere are hidden. Mint and apricot identify the models in pair comparison. The arcs have different heights for legibility. In discovery, green and dashed red indicate the record outcome after reveal.

The picker projects visible airports into screen coordinates and looks for the nearest point to the cursor. Rotating or zooming updates those positions. A drag is distinguished from a click. Search remains available if WebGL is unavailable.

### Distance, inspection and offline use

**Measure** uses the haversine formula on a sphere of radius 6,371.0088 km. One statute mile is 1.609344 km and one nautical mile is 1.852 km. JFK–LHR rounds to 5,540 km. Wind, airspace and approach paths can change actual flown distance.

Airport inspection uses EOX map tiles when available. Offline mode uses a local NASA regional view. Runway details come from matched metadata. None of those display layers changes the graph prediction.

## Set up a working copy

Use Python 3.11, a recent Node.js with npm and the project root as your working directory. On the development Mac, Node 26 and native arm64 Python 3.11 were used. A fresh installation needs internet access to fetch packages.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci --prefix web
npm run dev
```

If the project environment already exists, start with `npm run dev`. Open [127.0.0.1:8000](http://127.0.0.1:8000/). Use Control-C in the launcher terminal to stop both servers. For local-only imagery, start with `npm run dev -- --offline`. No account, token or environment file is needed for local predictions.

### Choose the right mode

| Goal | Command from the project root |
| --- | --- |
| Edit the frontend and see updates | `npm run dev` |
| Serve the already compiled app separately | `.venv/bin/python -m tools.serve --port 8010` |
| Rebuild the local compiled app | `npm run build` |
| Check backend and evaluation logic | `.venv/bin/python -m pytest -q` |
| Check graph projection and distance | `npm test` |
| Check the running globe with Chrome | `node web/tests/network.mjs` |

### What to check if the app stalls

- **Port in use.** Stop the previous instance you started or use the alternative packaged port. The root launcher needs both 8000 and 7860.
- **PyTorch fails before startup.** In a regular terminal run `.venv/bin/python -c "import torch; print(torch.__version__)"`. On the original Mac, a restricted sandbox interfered with CPU detection. Check that the interpreter and wheels match your CPU.
- **Old predictions after a refit.** The default launcher loads the staged bundle. Training files, exported serving data and staged files are distinct. Read the next two labs before replacing anything.

## Lab 1 · Run a prediction in Python

Activate the environment in the project root and start `python` or open the [project notebook](../notebooks/Route_Atlas.ipynb) with a Python 3.11 kernel. The following two code blocks share one session. They read only the bundled files.

```python
from space.service import load_service

service, reveal = load_service()
ids = {a["code"]: a["id"] for a in service.catalog["airports"]}
a, b = ids["KHI"], ids["MCT"]
result = service.compare(a, b)
print(result["pair"], result["shared_count"])
for name, outcome in result["models"].items():
    print(name, round(outcome["score"], 4), outcome["label"])
print(reveal(a, b)["listed"])
```

Expect the sorted pair `[2194, 2206]`, ten shared airports, SEAL 0.9924 and WalkPool 0.9885. Both predict True. Only the final line requests the archived listing.

### Inspect the mask and repeat the intervention

```python
graph = service.predictor.graph
sample = graph.subgraphs([(a, b)])
assert not sample.adjacency[0, 0, 1]
assert not sample.adjacency[0, 1, 0]
print(sample.mask.sum().item(), sample.drnl[0].tolist())
evidence = service.explain(a, b)
top = max(evidence["edges"], key=lambda e: abs(e["delta"]["seal"]))
print(top["a"], top["b"], round(top["delta"]["seal"], 6))
```

The sum of the validity mask is 24. Positions 0 and 1 have label 1. The next ten positions are shared neighbors with label 2. The largest absolute SEAL impact is approximately +0.001416.

**Try a stronger masking check.** Change the pair to KHI–DXB and rerun both blocks. This direct connection exists in the reference graph. Confirm that both adjacency entries are still false and the score can still be high.

## Lab 2 · Reproduce the ranking and fitting

Continue from Lab 1 with `service` and `ids` available.

```python
origin = ids["KHI"]
ranked = service.discover(origin)
print(ranked["candidates"])
answers = service.recover(origin)
for name, rows in ranked["models"].items():
    hits = sum(answers["models"][name]["listed"][:10])
    print(name, rows[0], hits / 10, hits / answers["hidden"])
```

Expect 3,256 candidates and first destination 2194. SEAL gets 0.30 precision and 0.25 recall. WalkPool gets 0.50 precision and about 0.417 recall. For an arbitrary origin, guard against a zero hidden count before computing recall.

### Refit in a separate directory

The notebook defaults to reading packaged results. Set `REBUILD_DATA` to audit raw inputs, `REFIT` to retrain the worldwide pair and ten USAir pairs, and `RERUN_EVALUATION` to repeat the supplementary experiments. Run the cells in order. Temporary outputs are isolated from the staged app. The live service examples in the notebook use the bundled worldwide checkpoints.

For a smaller terminal experiment, exit Python, activate the environment and use a fresh output directory. These commands use the prepared data and leave the live models alone.

```sh
mkdir -p .cache
run=$(mktemp -d .cache/study.XXXXXX)
python -m src.train --dataset world --output-dir "$run"
python -m src.evaluate --checkpoints "$run/world" \
  --output "$run/evaluation.json"
```

Compare the new `metrics.json` and `evaluation.json` to the original run. Exact times vary. Model scores may differ on other hardware or package versions. To regenerate the actual serving catalog, `python -m src.export` reads the canonical `artifacts/world` directory. Only use it with the corresponding dataset and checkpoints. See the [release guide](deployment.md) for staging.

## Find the code behind each claim

| When you want to understand… | Open this path in the project |
| --- | --- |
| Parsing, cleaning, canonical pairs and splits | `src/prepare.py` |
| Local graph extraction, DRNL and masking | `src/models.py` → `ReferenceGraph` |
| Neural layers and batching | `src/models.py` → `SEAL`, `WalkPool`, `Predictor` |
| Training, early stopping, threshold and timings | `src/train.py` |
| Ablations, country holdout and ranking | `src/evaluate.py` |
| Matching, bootstrap and calibration | `src/evaluation_metrics.py` |
| Exporting the catalog and historical lookup | `src/export.py` |
| Live comparisons, ranking and edge removal | `space/service.py` |
| Gradio and REST entry points | `space/app.py` and `space/api.py` |
| Release checks, serving and private packaging | `tools/stage_release.py`, `serve.py` and `package.py` |
| Startup, proxy and frontend build | `web/dev.mjs` and `web/vite.config.ts` |
| Request validation and cancellation | `web/src/api.ts` and `App.tsx` |
| Discovery and sensitivity panel | `web/src/NetworkPanel.tsx` |
| Camera, picking, markers and route overlays | `web/src/globe/` |
| Airport views and measurement | `web/src/AirportDetail.tsx` and `distance.ts` |
| Aggregate benchmark and experiment display | `web/src/LabDialog.tsx` and `Evaluation.tsx` |

### Where the live results come from

`artifacts/world` holds exported development artifacts. `artifacts/release/space` contains the checked serving copy. `artifacts/frontend` contains the compiled site. The app obtains predictions at request time. Supplementary tables are built from `artifacts/evaluation.json` and displayed only for the matching run ID.

A model repository stores code and learned weights. A running Space must also load a compatible graph, construct features and answer requests. A static website alone cannot execute the current Python service. Public hosting and instructor approval remain unverified. See [deployment notes](deployment.md) before a future release.

## Practice explaining it aloud

### Give a one-minute answer

“We hide historical airport connections and ask two graph neural networks to recover them. Both see the same local network with the proposed link removed. SEAL labels airports by their positions and classifies the neighborhood. WalkPool studies how learned walks change when we add the proposed link. WalkPool ranked the worldwide test pairs better, while SEAL made a faster individual prediction. Matching plausible alternatives made the task much harder. We also ranked destinations from single airports and inspected how predictions respond to removing nearby links.”

### Questions to answer without reading

**Why can two cities have a high score and no listing?** They may share network patterns with listed pairs. Unlisted pairs are far more common in full discovery than in the balanced training sample. The historical archive may also be incomplete.

**What would change if flights were directed?** Keep ordered pairs, separate incoming and outgoing neighbors, redesign features and splits, then retrain. The current system deliberately merges directions.

**Why use a fixed graph?** It gives both models a consistent view and prevents held-out worldwide positives from entering graph features. The cost is a sparser network, especially at small airports.

**Does a negative impact mean a route is bad?** It means hiding that neighboring edge increased one model’s score for one target. It says nothing about safety, customer preference or profitability.

**Which model should we pick?** For our retrieval and matched-pair results, WalkPool has the stronger evidence. For a latency-sensitive single-pair task SEAL has a faster measured forward pass. End-to-end performance still needs measuring in the actual deployment.

**How would we predict a genuinely new route?** Define a future time window, obtain dated network snapshots and relevant features available at the cutoff, and train on earlier periods. Test on later dates with realistic candidate prevalence. The current experiment reconstructs one historical archive.

## Exercises and answer key

### Try these before reading the answers

1. The graph contains A–C, B–C, A–D. Add B–D. Which nodes are now shared neighbors? What are their DRNL labels?
2. A model scores five destinations. The archive flags in rank order are false, true, false, true, false. The origin has eight hidden listings. Find precision@5, recall@5 and reciprocal rank.
3. A score changes from 0.60 to 0.67 after removing one link. Find the impact and state whether the class changes.
4. A proposed feature is the number of carriers in the answer table for the candidate. Would it be a fair input? What would you use instead?
5. A teammate says that 98.13% of the ten best suggestions should be correct because WalkPool’s worldwide AUC is 0.9813. Explain the error and identify a better metric.
6. Design an experiment that distinguishes the effect of position from elevation.

### Check your reasoning

1. C and D are one step from each root. Both receive label 2. The proposed A–B connection remains masked.
2. Precision is 2/5 = 40%. Recall is 2/8 = 25%. The first hit is at position two, so reciprocal rank is 1/2.
3. Impact is 0.60 − 0.67 = −0.07. The original edge decreased this score. Both values stay above 0.50, so both verdicts are listed.
4. Carrier count for this candidate would leak the historical record. Use a visible structural feature such as masked endpoint degree or shared-neighbor count.
5. AUC measures pairwise ordering over the chosen sample. Precision@10 directly measures the correctness of ten suggestions. WalkPool’s measured macro average was about 12.7% across the sampled origins.
6. Train structure-only, position-only additions, elevation-only additions and both additions. Use identical partitions, multiple seeds and the same metrics. Compare the changes on the same examples. Treat further analysis on an already examined test split as exploratory.

## Sources and further reading

### First read the primary research

1. Muhan Zhang and Yixin Chen. [Link Prediction Based on Graph Neural Networks](https://proceedings.neurips.cc/paper_files/paper/2018/file/53f0d7c537d99b3824f0f99d62ea2428-Paper.pdf). NeurIPS 2018. Read Sections 3–5 and Tables 1–2. [SEAL reference implementation](https://github.com/muhanzhang/SEAL/tree/ca1f019a15fb0c21796042165b4e6bee73981dd3).
2. Liming Pan, Cheng Shi and Ivan Dokmanić. [Neural Link Prediction with Walk Pooling](https://openreview.net/forum?id=CCu6RcUMwK0). ICLR 2022. Read Section 3, Equation 4, Tables 2–3 and Appendix B. [Author implementation and shared splits](https://github.com/DaDaCheng/WalkPooling/tree/df01cfc293e429d09ad51f83bc831f3ca9ff098c).
3. For the SEAL classifier, see [An End-to-End Deep Learning Architecture for Graph Classification](https://ojs.aaai.org/index.php/AAAI/article/view/11782), Zhang and colleagues, AAAI 2018.

### Trace a number back to the project

- [Paper scope](paper-scope.md) maps the publications to our adaptations. [Model notes](models.md) describe the exact code. [Evaluation protocol](evaluation.md) gives the sampling choices and their limitations.
- [Worldwide metrics](../artifacts/world/metrics.json), [USAir summary](../artifacts/usair-summary.json) and [supplementary results](../artifacts/evaluation.json) contain the measured numbers. [Run the notebook](../notebooks/Route_Atlas.ipynb) to check them.
- [OpenFlights](https://openflights.org/data.php), [Kaggle archive](https://www.kaggle.com/datasets/arbazmohammad/world-airports-and-airlines-datasets), [OurAirports](https://ourairports.com/data/) and [NASA texture credits](../web/public/earth/ATTRIBUTION.md) document data and imagery. See the [project README](../README.md) for all software and imagery credits.

### What to investigate next

Choose one high-scoring miss. Inspect the shared neighborhood, then compare the two removal rankings. Write down one hypothesis about the error and one experiment that could disprove it. A good explanation distinguishes what you measured, what you inferred and what remains unknown.

The authors’ papers supply the methods. The numerical walkthroughs, diagrams, code examples and supplementary experiments in this guide describe Route Atlas. The class report, presentation and recorded demonstration accompany this edition.
