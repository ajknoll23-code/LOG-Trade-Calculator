# LOG bulk Fair Value reprice: shadow only

**Recommendation: pilot the conservative 138-player candidate without changing quotes.** This is a testable pricing proposal, not a production release. Main and the deployed index are unchanged, and the research diff does not import anything into the application.

## What was tested

| Candidate | Quotes that would change | Changes to verdict label (36,000 seeded player-only offers) | Package applicability switches |
| --- | ---: | ---: | ---: |
| Full half-distance move | 542 | 16,087 | 5,312 |
| Directional, cap 8%, position budget neutral | 331 | 5,834 | 1,986 |
| Directional, cap 5%, position budget neutral | 331 | 4,220 | 1,532 |
| Directional, cap 2%, position budget neutral | 331 | 1,850 | 733 |
| QB/DL only, cap 5% | 80 | 1,553 | 589 |
| Neighbor swaps | 202 | 1,482 | 573 |
| Neighbor swaps, dated availability protected | 144 | 1,079 | 412 |
| **Neighbor swaps, also protect questionable** | **138** | **1,029** | **400** |

The last rule exchanges two *existing* quotes at the same position. It only allows two adjacent, uniquely priced, movable rows. The more affordable player needs a material rank lead in the two-year forecast, scoring-only forecast, and 2028 component. The difference cannot exceed 5% of the cheaper quote or 250 FV. It cannot move pinned values, uncertain identities, rows without all forecasts, kickers or picks. The extra safety sensitivity also protects dated inactive/IR/out/suspended/questionable-type statuses and flagged market/production contradictions. Its largest individual price move was **132 FV**, and 66 of 69 pairs had the same forecast direction one completed week earlier. Those guards are not an assertion of current medical status or full validation of this narrowed candidate.

**What is exact:** the price multiset remains identical at each position. For the selected disjoint pairs, mapping the assets in an offer to their swap partners is an involution: on the mapped offer the new assessment sees the old price, position, type and count for every asset. With picks fixed it gives exactly the same raw totals, adjusted totals, verdict, and package branch. The actual production engine confirmed the analytic result on 26,904 player/mixed fixtures (8,980 included picks). This says nothing about a particular **unmapped** offer; a cross-position player in between the two quotes is not protected from an ordering change.

**Why the package issue blocks a blind rollout:** under the strict pilot, one simulated CeeDee Lamb package changed the raw margin by only **15 FV**, but crossed the size-three eligibility boundary, adding **5,771 FV** of consolidation adjustment and flipping the favored side. In the 36,000-offer study, 414 strict-pilot cases changed verdict only once the package rule was recomputed. Holding the old premium fixed is a diagnostic, not a proposed production fix. In the separate 12,000 pick-inclusive scenarios, no package bonus was applied under either price set; 469 of 6,000 deliberately near-boundary verdicts changed versus only 5 of 6,000 away from the boundary. These are stress cases, not an estimate of trade outcomes or error rates.

## What supports it and what doesn't

- **2026 archived prices vs. actual next-three-week scoring:** four nonoverlapping blocks (after Weeks 2, 5, 8, 11), 1,427 player/checkpoint appearances. The original analytic swap rule improved 184 changed head-to-head scoring orders and worsened 78. All four blocks improved. Restricting to players with an observed raw outcome row gave 178 versus 75. Counting each distinct pair only once gives 97 wins, 55 losses and 2 ties on its first appearance (64% among decisions), a more cautious estimate. [Paired sensitivity](PAIRED_INFLUENCE.json) includes leave-one-player/window checks; none of this is a controlled trade-price experiment. These compare short-window LOG points, not dynasty or trade outcomes. The 138-player availability sensitivity was not retroactively applied with today's injury flags.
- **Historical two-season performance:** 2018–23 origin seasons × W6/W10/W14, 29,431 exact player/checkpoint observations, original LOG-scored Sleeper outcomes. When the original rule changed an untied order against a prior-score model, 4,029 changes helped and 1,033 hurt. The past baseline is an exact chronological *prior-performance proxy*, not reconstructed historical LOG FV. Today's positional curve is only a stress scale. Point-in-time features are cut at the recorded NFL week; completed-season targets are embargoed. Repeated players and cells are dependent; do not quote a simple binomial significance from these counts.
- **Current markets:** two similar formats, [FantasyCalc](https://fantasycalc.com/about) and [StatChasers](https://statchasers.com/dynasty-command/help/dynasty-values-api), exact ID and offensive position. Both favor 37 of 43 fully comparable original swap pairs or 25 of 29 conservative pairs. Their boards correlate strongly (~.93 on the matched sample) and neither matches LOG IDP scoring. This is agreement, not independent economic proof. No third-party quotes are republished.
- **Real LOG exchanges:** 27 completed trades archived, ten initially with complete contemporaneous assets, six replayable with all player forecasts also matched. All six included picks; keep original pick terms unchanged. Original swaps narrowed the raw price gap in three, widened it in one, and left two unchanged. Accepted deals are not necessarily fair and this sample is too small to set a numeric exchange rate. The submitted league preferences had only 11 exact matched ballots from one contributing member, so they do not rescue the empirical case.
- **Training stability vs actual prediction:** 400 whole-training-season refits of the pre-existing two-stage model changed none of the 69 conservative directions; this reflects uncertainty from that training sample and model, not outcome accuracy or market agreement. Scores and picks remain frozen for a genuine forward check.

For the larger stale-prior cases the careful swap rule leaves alone, see [the individual outlier review](OUTLIERS.md).

## Separate cross-position starter test

A second model learns marginal weekly LOG football points: optimize the 12 league lineups as one player pool, respecting dedicated slots and nested FLEX/SUPER_FLEX/IDP_FLEX, remove an individual starter, and re-optimize. The exact difference is points the player added above all other eligible NFL options. This is an idealized league-wide lineup counterfactual, not an actual waiver player, roster or trade price. The greedy optimum for nested eligibility was reproduced against an independent linear-assignment solver on 45 randomized lineups and with each player removed.

Under current slot counts it found 11.67 of the future top 24 vs 10.33 for ranking by expected total points, but it lost overall ranking accuracy against the **same future marginal target** (.686 vs .697). The slot model aligned better with the order of 296 usable exact-ID LOG startup picks under the **old** format (.747 vs .671 rank correlation), while doing worse on IDP alone (.619 vs .697). That's useful evidence that lineup scarcity helps explain how the league drafted, not enough to move the cross-position price curve. One startup, veteran-only comparable set, no auction prices, no historically reconstructed same-week FV.

See [the safety appendix](SAFETY.md) for the full 1-for-2 domain, old/new quote mixing and experimental package taper. [Private pilot plan](PROSPECTIVE_PILOT.md) and [full-quote capture](CAPTURE.md) describe the exact test that could earn a release. Start smaller if needed: 48 offense quotes meet both outside market and prior-week confirmation, but even that variant changes 418 of 36,000 synthetic verdicts.

## Reproduce, isolate, and follow up

Research directory based on immutable PR #100 head `05a3ae2d05c063c601a1e5423599c536a8cc8908`; runtime replay pinned to identical production files on `main` `c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2`. No raw vote sheet, copied vendor values, draft owners, personal rosters, candidate price book or real transaction receipts are checked in. All scenario outputs are local files or the owner's workbook. [Aggregate results](RESULTS.json) include pretrade exclusion counts, historical cells, panel hashes, and a clearly synthetic package witness.

Prerequisites Python 3.12, numpy, pandas, scipy, scikit-learn and openpyxl (for workbook only); Node.js 22. Use approved public data [nflverse schedule and stats](https://github.com/nflverse/nflverse-data), historical participation, the vetted exact Sleeper crosswalk and archived official raw categories. Base input recipe is in [PR #100's runbook](../fv-weekly-usage-v1/RUN_MULTIWEEK.md). The source exact check admitted 346,784 historical official game rows. Current W15 was not treated as complete; football features stop at W14.

From this directory; paths are local scratch, never production:
```sh
export OPENBLAS_NUM_THREADS=1
python -m unittest -v test_bulk
python build_features.py "$PUBLIC_INPUTS" "$OUT"
python repricing.py "$EXACT_CURRENT_QUOTES" ../fv-weekly-usage-v1/multiyear-board.csv ../fv-weekly-usage-v1/idp-eligibility-shadow.csv "$OUT" --current-forecasts "$OUT/current-forecasts.csv"
python evaluate.py ../.. "$PUBLIC_INPUTS" "$OUT"
python starter_marginal.py "$PUBLIC_INPUTS" "$OUT" ../..
python availability_guard.py "$OUT/scenario-board.csv" ../../data/players_cache.json ../fv-weekly-usage-v1/market-triage.csv "$OUT"
python stability.py "$OUT"
python persistent_swaps.py "$OUT"
python startup_choice_check.py "$PUBLIC_INPUTS" "$OUT" "$LOCAL_STARTUP_DRAFT_RECEIPT" "$LOCAL_STARTUP_PICKS_RECEIPT"
python vote_replay.py ../.. "$PUBLIC_INPUTS" "$OUT" "$LOCAL_CONFIGURED_LEAGUE_VOTE_RECEIPT"
python market_pair_check.py "$OUT/availability-sensitivity.csv" "$FANTASYCALC_RECEIPT" "$STATCHASERS_RECEIPT" "$OUT"
node ../fv-weekly-usage-v1/verdict_boundary_causes.cjs ../.. "$OUT/scenarios.json" half cap08 cap05 cap02 qb_dl_cap05 adjacent_swap >"$OUT/production-verdict.json"
node package_decomposition.cjs ../.. "$OUT/guarded-scenarios.json" adjacent_swap swap_guarded_current swap_guarded_strict_current cap05 cap05_guarded_current >"$OUT/package-decomposition.json"
node pick_and_boundary_stress.cjs ../.. "$OUT/guarded-scenarios.json" half cap08 cap05 cap02 qb_dl_cap05 adjacent_swap swap_guarded_current swap_guarded_strict_current >"$OUT/mixed-boundary.json"
node verify_curve_invariance.cjs ../.. "$OUT/guarded-scenarios.json" swap_guarded_strict_current >"$OUT/curve-invariant.json"
python export_preview.py "$OUT" "$REVIEW_XLSX"
```

Only when both seasons are final, grade the pinned [revision 2 pair manifest](frozen-preview-pairs-v2.json) under the exact frozen scoring. Revision 2 normalized the archive's short suspension label and fails closed when active status is not verified. It removed one candidate pairing and admitted a different one, preserving the count of 138. [Revision 1](frozen-preview-pairs.json) remains immutable for provenance.
```sh
python prospective_pairs.py grade frozen-preview-pairs-v2.json "$LOG_SCORING" "$SCHEDULE" "$FUTURE_RAW_STATS" "$FUTURE_NFLVERSE_STATS" "$FORWARD_REPORT" --frozen-sha256 680892b37aff9fac9bea34e6dfbb65a28e7b111a68940e6ea8a8fb9b62381b22
```
For 2027 alone, explicitly add `--year-one-only`; report it as first-season only. Do not use a partial or single year to pass the two-season gate. Require at least 30 clean pre-trade receipts before interpreting numeric calibration, report touched cases separately, and run the identical package engine before proposing approval. Prospective experiment is reversible and only a forecast; do not deploy while exact trade-value evidence and package risks remain unresolved.
