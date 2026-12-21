# Full-board valuation review: refresh inputs before changing prices

**Recommendation:** The first numerical pilot should be the six defenders who pass the missing-input and heavy-big-play tests, not a single wholesale price reset. A separate [pre-roster parity fix #105](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/105) reconciles 11 initial quotes to the values already used after loading. It affects zero loaded prices across three data-load orders. The independent [decision-first display #104](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/104) shows lineup fit and flags when package math reverses the raw lead.

## Where a weekly refresh helped football predictions

From each 2018–23 origin, only train on two-year outcomes already completed before that origin. Compare last-year-only estimates with one using current-year scoring and role, then evaluate against the following two completed seasons. Rates are pair-order accuracy averaged evenly by archive year/checkpoint, within model roles. The newest complete holdout is full 2025 scoring from 2024 checkpoints.

| Role | Older holdouts: fixed → refreshed | Newest full holdout, top 12 delta | Recommendation |
| --- | --- | --- | --- |
| QB | .673 → .740 | +1.5 pp | Keep starter-security review separate. |
| RB | .718 → .762 | +1.0 pp | Refresh usage and availability; no wholesale rank reset. |
| WR | .742 → .782 | +10.1 pp | Use the existing conservative WR queue. |
| TE | .725 → .772 | +14.1 pp | Strong top-tier signal; no individual TE numerical change passed the current adverse screen. |
| DL | .707 → .744 | +1.0 pp | Prioritize exact production omissions first; don't assume NFL and LOG positions are identical. |
| LB | .673 → .735 | −33.3 pp | Keep top-tier prices stable. Newer top-LB outcome predictions deteriorated. |
| DB | .664 → .705 | −6.6 pp | Review measured role and opportunity; no broad reset. |
| K | n/a | n/a | Refresh official actuals, not long-term estimates. |

The newest complete top-TE result had 14 distinct players, with a player-cluster paired sensitivity interval of +0.7 to +31.0 percentage points. The other non-WR top-group intervals include zero. 2025 → 2026 W1–14 is a separate partial outcome window, not another completed season. Against actual dated 2026 LOG boards and the next three weeks of points, a 12%-capped production-ratio tilt modestly improved QB, RB, TE, DL, WR and DB orderings; LB did not clearly improve. Neither points comparison validates absolute trade value.

## Initial screen: ten active missing-input defenders

47 runtime-only non-kickers use the .15 production fallback. Twenty played enough to check; eleven passed adverse scoring tests (remove the best two games, halve TD contributions, retain prior-year scoring, and penalize the replacement comparison). Ten also passed current availability checks; Chuck Clark is held because the provider reports a suspension status. [New England](https://www.patriots.com/news/game-preview-patriots-at-chiefs-nfl-week-15) confirms Ponder's 8.5 sacks, and its [depth chart](https://www.patriots.com/team/depth-chart) gives Ponder and Jacas edge roles. LOG eligibility remains separate.

| Exact player | Current | 15%-cap shadow | 35%-cap shadow |
| --- | ---: | ---: | ---: |
| Deonte Banks | 718 | 825 | 906 |
| Will Lee III | 718 | 825 | 969 |
| Byron Murphy Jr. (DB) | 641 | 737 | 865 |
| Davison Igbinosun | 556 | 639 | 750 |
| Adetomiwa Adebawore | 767 | 882 | 1,019 |
| Princely Umanmielen | 767 | 882 | 929 |
| Elijah Ponder | 767 | 882 | 1,035 |
| Gabe Jacas | 537 | 617 | 724 |
| Kendal Daniels | 924 | 1,062 | 1,247 |
| Jeremiah Trotter Jr. | 852 | 979 | 1,150 |

These are native math replays, not validated exchange prices. The lower move is the better first shadow. Both variants affect ten loaded quotes and zero static quotes; exact identity preserves Byron Murphy II (DL). Price caps use the actual quote formula, not naive multiplying. The larger variant changed 471 of 36,000 constructed verdict labels, including 66 that only changed after recomputing package behavior. These are stress tests, not frequencies for real offers. There is no standalone comparable trade in the current LOG archive that settles these ten players' price amounts.

In 406 historical IDP seasons for newly active roles, the capped analogue improved two-year pair ordering versus a coarse fallback age ladder (DL .520 vs .449, LB .579 vs .509, DB .536 vs .421). Full scoring forecasts were materially stronger than the cap proxy. The baseline is an explicitly synthetic fallback analogue, not archived LOG values. The Week 16 lineup stress also left Ponder and Chubb on the bench across all 12 equally tested current rosters; this data supports moving from an empty input, not pricing either as an immediate lineup upgrade.

## Final adverse check narrows the pilot to six

Repeat the screen after halving volatile IDP credit for sacks, hits, tackles for loss, turnovers, defended passes and related big plays, while keeping solo and assisted tackles intact. Six active defenders still meet both the replacement stress and 95% signed-resample gate. The four DLs have usable football inputs but don't clear this extra price gate. Elijah Ponder remains directionally higher under the adverse replacement check but only holds in 88.8% of conditional bootstrap draws; Gabe Jacas 86.1%. Don't promote either on this evidence.

| Final conservative review-only input pilot | Current | Native shadow |
| --- | ---: | ---: |
| Deonte Banks | 718 | 803 |
| Will Lee III | 718 | 825 |
| Byron Murphy Jr. (DB) | 641 | 737 |
| Davison Igbinosun | 556 | 639 |
| Kendal Daniels | 924 | 1,062 |
| Jeremiah Trotter Jr. | 852 | 979 |

The native replay moves exactly those six on all three hydrated boards, zero static values, and preserves every other quote, position and pin. 180 of 36,000 synthetic labels changed, with 42 package-applicability switches. No one should infer real offer frequencies or exact accepted prices. Keep the current fallback rule for anyone without independently measured inputs; never promote someone on a roster label alone.

A clean checkout independently reproduced all 629 Week 14 input records, kept the prior historical forecast artifact unchanged, rejected premature Week 15 output, and matched the native pilot replay.

## Reproduce

Use the verified Week 14 inputs. The scripts all_position_recent_holdout.py, all_position_forecast_uncertainty.py, stiffness_of_position_refresh.py and all_position_drift_review.py reproduce the independent timing and forecast checks. The scripts non_wr_production_sensitivity.py (runtime-floor-only), floor_cohort_historical_check.py, and runtime_floor_native_pilot.cjs reproduce the missing-input screening and native quote replays. The latter writes only a temporary calculator copy. Pass its scenario matrix to the package stress scripts, never to production. [The full-board input refresh](ALL_POSITION_INPUT_REFRESH_DEC21.md) and this pricing analysis are separate drafts.
