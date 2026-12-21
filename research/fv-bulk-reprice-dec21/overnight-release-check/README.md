# Overnight review: case-price transition safety

No values published. This exercise separates loading consistency, a candidate price, and the behavior of the existing package adjustment. It does not fit or rewrite a premium. Live main was pinned at 621384bc. Before numerical release, approve the exact candidate and verify the saved-basket transition freshly against whatever revision is public that day.

| Asset | Public | Lower test | Conditional test | Why |
| --- | ---: | ---: | ---: | --- |
| Bryce Young | 3,946 | 4,259 | 4,350 | Native [QB evidence #107](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/107); no Elite re-tag, uncertainty in the most recent holdout. |
| Jeremiah Trotter Jr. | 852 | 1,282 | 1,714 | [Conditional opportunity #108](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/108), low/high stress only. Present Philadelphia personnel is not a 2027 depth chart. |
| Emmett Johnson | 1,077 | 1,077 | 1,428 | [Peer-based offense test](../overnight-sparse-offense/README.md); recent workload warns against promoting the point price immediately. |
| Alex Anzalone | 2,407 | 2,407 | 2,407 | Full-time is playing time, not a scoring/price bonus. |

Both joint scenarios reproduced in the native quote math. Lower changed 1 static and 2 loaded, conditional changed 2 static and 3 loaded, with identical results in three roster orders and no initial/loading discrepancy for affected static players.

The selected 19,411 **synthetic** one-for-two/three and multiple-case offers show why this cannot be “just swap in the new figures.” Lower and conditional modes flipped package support in 1,021 and 1,601 stress cases. When old and new complete books favored the same side, a partially updated basket could still favor the opposite side in **12 lower / 133 conditional** test cases. The conditional example with the biggest premium move shows **0 → 4,572.88** package adjustment even though the raw margin shrank; see exact sides in [the receipt](CASE_TRANSITION_RISK_DEC21.json). These are targeted stress counts, **not incidence rates or proposals to execute**. A simple warning label doesn't remove the underlying premium cliff.

Release sequencing:
1. Review [the display draft #106](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/106). No price changes. Verify exact deployed hashes on approval.
2. Review [atomic saved-quote draft #103](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/103) first if any numbers will move, so a refresh never writes only part of a basket. #106 + #103 combined locally without conflicts and passed the native quote release gate as well as actual browser tests at 320, 390 and 1280 px. Atomic refresh addresses partial writes, not the economic cliff.
3. Keep a dated price comparison next to any review batch. Confirm that the complete current book and proposed book both use exact player IDs and unchanged pick values. Inspect package-switch witnesses. Escalate genuine raw/adjusted disagreement as a separate choice, not a new production premium.
4. No broad price release until the closed Week 15 input rerun, independent validation and an explicit decision.

To reproduce in pinned main: generate fixtures with `snapshot_scenarios.py ../W14_REPRICE_BOARD_DEC21.csv <output-dir>`, run `../w14_reprice_replay.cjs` with each native JSON, then call `node case_price_transition_risk.cjs <pinned-main> <output-dir>/preview_board.json <output-dir>/transition.json`.

**Native browser cross-check of the release guard.** For a deliberately hypothetical Bryce Young vs. Emmett Johnson + Jeremiah Trotter Jr. + Kyler Murray trade, the exact old book is 3,946 vs 5,895 (strong B); the complete conditional book is 4,350 vs 7,108 (strong B). A simulated partial refresh of only Bryce and Emmett instead gives slight A despite raw 4,350 vs 6,246, because existing package adjustment jumps from zero to 2,374.388. In Chromium, the combined #111 build kept all old values before refresh, refused any writes with one wrong ID, then updated all three eligible assets together and kept the complete-book strong B verdict. Repeat outputs were identical at 320, 390 and 1280 px. [Native receipts](ATOMIC_REAL_CASE_BROWSER_DEC21.json); [exact synthetic fixture](MIXED_CASE_WITNESS_DEC21.json). Replay against the combined draft checkout with `node atomic_real_case_browser.cjs <absolute-checkout> MIXED_CASE_WITNESS_DEC21.json <report.json>` and Playwright/Chromium installed. No published valuation data was modified.
