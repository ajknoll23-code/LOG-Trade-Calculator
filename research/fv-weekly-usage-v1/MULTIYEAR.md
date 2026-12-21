# LOG Fair Value: weekly updates over a two-season horizon

**Shadow research only. The calculator still uses its existing player prices.** The output is a production ranking, not a trade price or a new dynasty market feed.

## What I would keep

1. **Compute a weekly update but smooth the result.** The exploratory cadence replay (Weeks 4–16, same Week 4 player pool) scored .754 for immediate weekly updates, .752 for a 40% new / 60% prior model forecast, .748 for every four weeks and .724 for freezing after Week 4. Smoothing reduced changes larger than five positional percentile points from **7.9% to 2.0% of weekly player updates**, without materially losing the ordering benefit. This is a forecast policy, not a quote policy.
2. **Model games with unit snaps and points per such game separately.** On 29,431 exact-scoring checkpoint observations from 2018–23 decision seasons, the model improved two-year correlation .733 to .743 and mean absolute error 59.0 to 56.1 points. The cleaner finalists were **DL and QB**: positive rank changes in each of six origins, including the two latest. DL improved top-12 capture; QB top-12 overlap was slightly worse on the main discount although prior-ranked top-24 ordering improved. Aggregate top-24 ordering did not improve. This is not evidence to promote a broad price multiplier.
3. **Keep injuries and depth as evidence, not a default discount.** Adding dated injury report and reserve-status features made two-year ordering worse (.743 to .737), even for the recently reported group. It improved expected-games MAE a little without improving the combined ranking. Keep showing verified current circumstances separately.

| Position | Frozen prior-only | Weekly scoring | Games × production | Why care |
|--|--:|--:|--:|--|
| QB | .578 | .732 | .746 | Main finalist for job/role testing; mixed top-12 result |
| RB | .584 | .734 | .749 | Better overall, but lost badly in pre-ranked top 24 |
| WR | .644 | .757 | .768 | Positive aggregate; one latest origin lost |
| TE | .578 | .737 | .744 | Lost both latest origins despite aggregate gain |
| DL | .597 | .732 | .742 | Six of six wins, better top-12 capture |
| LB | .564 | .730 | .738 | No broad scarcity claim |
| DB | .577 | .708 | .712 | Small gain; no automatic premium |

Outcome = next season's regular-season LOG points + 0.65 × the following season. No decision-season games count toward the outcome. Both outcomes are complete before a season can be used to train a subsequent checkpoint; the latest training origin is forecast season minus three. Seasons through 2020 are standardized to the 17-game scale; a traded player can play an extra game. The two alternate discounts and Year 2 alone are sensitivity checks, not tuned weights. Similar players and label seasons repeat; block results from six overlapping origins do not constitute six fully independent experiments. Training, resets, roster policy, gates and diagnostic scope are documented in [protocol.md](protocol.md).

## The live price cross-check

The [frozen comparison](multiyear-board.csv) covers **527** exact same-position IDs from the 661-quote board. It includes executable current FV, ranks from both future horizons, a scoring-only model, the games × production model and fixed predeclared blends to grade later. Study features end after Week 14; later injury or game data were not smuggled into forecasts. Current FV was captured on December 20 Arizona time using the exact production replay at commit `c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2`.

| Player | Current FV rank in same panel | Two-year forecast rank | Adverse scenario range |
|--|--:|--:|--:|
| Brock Purdy | QB13 | QB3 | QB2–5 |
| Joe Burrow | QB16 | QB10 | QB10–15 |
| Matthew Golden | WR43 | WR9 | WR8–22 |
| Justin Jefferson | WR32 | WR16 | WR16–22 |
| Jalen Hurts | QB4 | QB25 | QB12–26 |
| Maxx Crosby | DL1 | DL5 | DL2–5 |

Adverse scenarios separately cap the two most productive games at the third highest, increase the weight of prior scoring, or simulate restored game availability for eligible players with little current playing time. The ranges are **sensitivity checks, not probabilistic confidence intervals**. Purdy and Golden remain the best upward review cases here. San Francisco's [five-year Purdy extension](https://www.49ers.com/news/49ers-sign-qb-brock-purdy-to-five-year-extension) and Green Bay's [2026 Golden game log](https://www.packers.com/team/players-roster/matthew-golden/logs/) are evidence separate from the formula. Hurts shifting to QB12 in the restored-availability scenario is a clear reason not to treat QB25 as his dynasty price; [Philadelphia's IR notice](https://www.philadelphiaeagles.com/news/eagles-place-jalen-hurts-on-injured-reserve-sign-jaydon-blue-to-the-active-roster-2026-nfl-week-6-panthers) confirms why the low-season-availability context matters, not future health.

An unprotected mechanical half-pull toward model ranks would move 508 matched prices by at least 1 FV, as many as 291 by at least 250 and up to 2,592 FV, including 14 matched pins. A separate guarded **stress test**, not a recommendation, preserves pins and rejects weak/conflicting moves but would still move 306 matched quotes. No dollar figure from that exercise is deployed. The two forecast families share data, so agreement is not independent confirmation. Fit a market scale on real pre-priced accepted LOG trades or wait for a valid independent target before changing numeric FV. Production output also cannot tell us whether a pick or a QB should be worth the same as a DL across positions.

## Sources and math controls

- 240 schedule-checked public [Sleeper stat](https://docs.sleeper.com/) weeks; 346,784 exact ID stat rows after deduplication and game/date/opponent checks. The inputs include historical team records, not the player object's current team. The latest proxy validation matched 2,539/2,737 actual LOG scores within 0.011; recomputing the same 2,737 with Sleeper raw categories matched every one. The stats forecast features still use [nflverse game data](https://nflreadr.nflverse.com/reference/load_player_stats.html), [PFR snaps via nflverse](https://nflreadr.nflverse.com/reference/load_snap_counts.html) and exact ID joins.
- Date mismatches did not create zeros. Verified official exclusions: [2017 Miami/Tampa moved to Week 11](https://www.nfl.com/news/buccaneers-dolphins-game-rescheduled-for-week-11-0ap3000000839621) and [2022 Buffalo/Cincinnati cancelled](https://www.nfl.com/news/nfl-announces-bills-bengals-game-will-not-be-resumed-this-week). Known unresolved inconsistent rows are excluded from the exact sensitivity, not treated as no output. The exact retrain remains retrospective; records are source-revision snapshots, not claims that each original API payload was archived immediately post-game.
- The exact-scoring sensitivity is a verification of labels on the same NFL seasons, not a new independent held-out era. Cohort qualification, source match failures, change in position treatment, and unusual ex-team games matter.
- Additional diagnostics tested date-gated injury notes, draft slot, exposure-based forecasts, top-12 probability, persistent-review gating, and role/scoring ablations. They are not independent confirmations; their position-level results and raw-file checksums are in [two-year-summary.json](two-year-summary.json). We did not promote any of them based on a subgroup or a one-year win.

## Reproduction and forward grade

See [RUN_MULTIWEEK.md](RUN_MULTIWEEK.md). The forward grader fails on a changed freeze, changed LOG scoring bytes, incomplete schedule, missing club stat receipts, or an unresolved source conflict for an individual. It is read-only and has no connection to production price files. The 2027 result will give an earlier one-year checkpoint from the separate original study; the frozen two-year comparison is not gradeable until 2028 ends.
