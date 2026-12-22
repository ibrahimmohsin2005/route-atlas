# Route Atlas presentation guide

Use [the learner’s guide](Route_Atlas_Learners_Guide.pdf) to prepare. Chapter 22 explains a disagreement, chapter 29 gives a one-minute answer and chapter 30 has practice questions. The [captioned recording](Route_Atlas_Demo.mp4) includes Discover and Explain and runs for 2 minutes 40 seconds.

Ibrahim Mohsin · 24108162  
Talha Zubair · 24108188

Open [Route_Atlas_Slides.pptx](Route_Atlas_Slides.pptx) in Presenter View for the full speaker notes. The timed talk runs 10 minutes. Keep slides 12–14 available for questions.

## Ten-minute run

| Time | Slide | What to show |
| --- | --- | --- |
| 0:00–0:35 | 1 · Route Atlas | Ask whether the historical snapshot lists a chosen airport connection. |
| 0:35–1:15 | 2 · The hidden link | Explain the undirected, zero-stop definition and point to the masked candidate edge. |
| 1:15–2:20 | 3 · The models | Describe SEAL’s structural labels and SortPooling and WalkPool’s comparison of walks. Name the compact adaptations. |
| 2:20–3:15 | 4 · The frozen graph | Explain the 60/20/20 positive split and the balanced held-out pairs. |
| 3:15–4:15 | 5 · Worldwide benchmark | WalkPool led on ROC-AUC and file size. SEAL had lower CPU inference latency. |
| 4:15–5:05 | 6 · USAir | Give the ten-split results and the published baselines. Mention the different inputs used by the paper variants. |
| 5:05–5:55 | 7 · Isolated airports | Explain the drop in recall when an endpoint has no visible links. |
| 5:55–6:45 | 8 · Disagreements | Of 383 opposite verdicts, WalkPool was correct on 248 and SEAL on 135. |
| 6:45–8:30 | 9 · Live comparison | Compare and reveal a pair, then rank Karachi destinations and explain a suggestion. |
| 8:30–9:25 | 10 · Integration | Walk through all six calls, local Gradio JS verification and pending publication. |
| 9:25–10:00 | 11 · Conclusion | State the measured trade-off and the limitation of sparse graph evidence. |

## Five-minute cut

Present slides **1 → 3 → 4 → 5 → 7 → 9 → 10 → 11**. Leave the other slides available for questions. Each speaker can take one block or alternate at the benchmark.

| Time | Slide | What to keep |
| --- | --- | --- |
| 0:00–0:20 | 1 | Introduce the historical question and both methods. |
| 0:20–1:05 | 3 | Give one sentence per method and identify the shared masked graph. |
| 1:05–1:40 | 4 | Explain that both methods score the same 7,610 held-out pairs. The test has equal listed and unlisted classes. |
| 1:40–2:25 | 5 | State 96.74% versus 98.13% ROC-AUC worldwide, then the CPU trade-off. The USAir means were 97.04% and 98.13% on the shared splits, close to the published 97.09% and 98.68% variants. |
| 2:25–3:05 | 7 | Use the recall chart to show why the aggregate ranking is incomplete. |
| 3:05–4:00 | 9 | Reveal a prepared pair, then show the captured discovery rankings and describe edge removal. |
| 4:00–4:30 | 10 | Explain the separate scoring and archive lookups and state publication status. |
| 4:30–5:00 | 11 | Close with the ranking, latency and isolated-airport results. The scores concern a sampled historical record. |

## Choosing the live example

Select **Predict**, then click two different airports or search by code. The second selection runs both models. Try JFK and LHR. Point out the Exploratory label and explain that some examples may have been seen during training. Only held-out pairs count toward the benchmark. An agreement gives a quick explanation of the two arcs. The **Open a disagreement** button in Benchmarks gives a case where `Listed` and `Unlisted` split. Airport search is an option when you want a location the audience recognizes. Check the selected pair and its record before the session, then return to the comparison state for the demo.

Read both verdicts before choosing **Reveal record**. Then open **Discover**, choose Karachi (KHI), select WalkPool and set the cutoff to 10. Read the top scores before choosing **Reveal records**. Five of 10 suggestions matched the archive. These recover five of Karachi’s 12 hidden routes. Select a destination and open **Explain**. Read the score change for one visible edge. If the service stalls, use the captured pair on slide 8 and discovery view on slide 9.

## Appendix discussion

Slide 13 gives the Karachi example in more detail. The service scored 3,256 candidates for Karachi after excluding reference neighbors and fitting and validation pairs. It breaks score ties by airport ID. Across 48 sampled origins with hidden listings, WalkPool averaged 12.7% precision at 10 and 40.1% recall at 10. Karachi illustrates a strong top-ten result.

Explain removes one visible edge at a time, rebuilds the graph input and rescores the candidate. The delta is original score minus the score after edge removal. WalkPool’s internal feature calculation compares states of the candidate edge. The [paper review](../docs/paper-scope.md) details the published methods and Route Atlas extensions.

Slide 14 covers matched negatives, U.S. label holdout, calibration and attributes. The holdout removed U.S.-incident fitting labels while retaining U.S. structure in the frozen reference graph. Compare the new and original checkpoint scores on the same 2,067 U.S.-incident test pairs. The [evaluation notes](../docs/evaluation.md) give full results, reliability bins, uncertainty and ablations. Coordinates and elevation were used in separately retrained variants. The globe uses the original structural checkpoints.

## Questions to prepare for

- **What did the models see?** Structural information from the same bounded, masked one-hop subgraph. Airport names, coordinates and imagery are for the interface.
- **How were the benchmark results timed?** One CPU thread, 100 pairs after 10 warmups. The slide’s bars show the per-model forward pass and sigmoid. The whole prediction includes feature construction and both models. These timings exclude API transport and browser rendering.
- **Why did the paper numbers differ?** The compact implementations use different node features, bounded neighborhoods and training settings. Compare methods on the ten shared splits and keep the architectural changes in view.
- **What does an unlisted pair mean?** The historical snapshot contains no zero-stop listing in either direction. Current flight service requires current data. Class balancing also changes the prevalence of listed routes in the test.
- **What works locally?** The Three.js frontend calls the staged Gradio API with the JavaScript client. The model repositories, Space and website await publication and public URL verification.

The presentation includes citations on slide 12. Full results are in [the worldwide metrics](../artifacts/world/metrics.json) and [the USAir summary](../artifacts/usair-summary.json).
