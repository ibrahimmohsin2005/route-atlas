# Route Atlas presentation guide

Ibrahim Mohsin · 24108162  
Talha Zubair · 24108188

Open [Route_Atlas_Slides.pptx](Route_Atlas_Slides.pptx) in Presenter View for the full speaker notes. The timed talk runs 10 minutes. Keep the reference slide available for questions.

## Ten-minute run

| Time | Slide | What to show |
| --- | --- | --- |
| 0:00–0:35 | 1 · Route Atlas | Ask whether the historical snapshot lists a chosen airport connection. |
| 0:35–1:15 | 2 · The hidden link | Explain the undirected, zero-stop definition and point to the masked candidate edge. |
| 1:15–2:20 | 3 · The models | Contrast SEAL’s structural labels and SortPooling with WalkPool’s comparison of walks. Name the compact adaptations. |
| 2:20–3:15 | 4 · The frozen graph | Explain the 60/20/20 positive split and the balanced held-out pairs. |
| 3:15–4:15 | 5 · Worldwide benchmark | WalkPool led on ROC-AUC and file size. SEAL had lower CPU inference latency. |
| 4:15–5:05 | 6 · USAir | Give the ten-split results and the published baselines. Mention the different inputs used by the paper variants. |
| 5:05–5:55 | 7 · Isolated airports | Explain the drop in recall when an endpoint has no visible links. |
| 5:55–6:45 | 8 · Disagreements | Of 383 opposite verdicts, WalkPool was correct on 248 and SEAL on 135. |
| 6:45–8:30 | 9 · Live comparison | Choose a pair, read the scores, then reveal the historical record. |
| 8:30–9:25 | 10 · Integration | Describe `/pairs`, `/compare` and `/reveal`. State that the Gradio JS client was verified locally and public deployment is pending. |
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
| 3:05–4:00 | 9 | Compare one chosen pair, read both verdicts, then reveal. Use a disagreement if it helps the explanation. |
| 4:00–4:30 | 10 | Name the separate calls and state the local verification and deployment status. |
| 4:30–5:00 | 11 | Close with the ranking, latency and isolated-airport results. The scores concern a sampled historical record. |

## Choosing the live example

Select **Predict**, then click two different airports or search by code. The second selection runs both models. Try JFK and LHR. Point out the Exploratory label and explain that some examples may have been seen during training. Only held-out pairs count toward the benchmark. An agreement gives a quick explanation of the two arcs. The **Open a disagreement** button in Benchmarks gives a case where `Listed` and `Unlisted` split. Airport search is an option when you want a location the audience recognizes. Check the selected pair and its record before the session, then return to the comparison state for the demo.

Read the two verdicts before showing the record. Let the audience see what the predictions say, then click **Reveal record** and explain the match against the snapshot. For an optional detour, hover to discover a nearby airport. Open its aerial view and choose Measure from that airport. Select a second airport, switch units and choose Done. This ruler works across the whole catalog and does not request a prediction. If the local service stalls, use the screenshots on slides 8–10 and describe the captured comparison as a recording of an earlier run.

## Questions to prepare for

- **What did the models see?** Structural information from the same bounded, masked one-hop subgraph. Airport names, coordinates and imagery are for the interface.
- **How were the benchmark results timed?** One CPU thread, 100 pairs after 10 warmups. The slide’s bars show the per-model forward pass and sigmoid. The whole prediction includes feature construction and both models. These timings exclude API transport and browser rendering.
- **Why did the paper numbers differ?** The compact implementations use different node features, bounded neighborhoods and training settings. Compare methods on the ten shared splits and keep the architectural changes in view.
- **What does an unlisted pair mean?** The historical snapshot contains no zero-stop listing in either direction. Current flight service requires current data. Class balancing also changes the prevalence of listed routes in the test.
- **What works locally?** The Three.js frontend calls the staged Gradio API with the JavaScript client. The locally packaged model cards, weights and Space await publication and public URL verification.

The presentation includes citations on slide 12. Full results are in [the worldwide metrics](../artifacts/world/metrics.json) and [the USAir summary](../artifacts/usair-summary.json).
