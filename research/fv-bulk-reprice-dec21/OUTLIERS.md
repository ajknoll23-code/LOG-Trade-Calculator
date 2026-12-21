# Which bigger discrepancies survive the small swap pilot?

The stricter pilot is an ordering change, not a full rebuild: its 138 moved quotes have a **median absolute move of 20 FV**. It leaves 17 of 28 previously robust outside/football rank-review leads unchanged. The 48-player offensive canary has a median absolute move of 26 FV. A small swap policy cannot by itself fix a legitimate 20–70-position disagreement.

## Four scope checks

Use exact same-player Week 7–14 Sleeper game rows with at least 50% recorded offensive participation, [NFL schedule and stats](https://github.com/nflverse/nflverse-data), and official scoring. Remove half of **receiving/rushing** TD points, then remove the two highest surviving games as a stress, not as the model's training target. Snap rate is not target share or a start-credit rule. New Week 15 official entries below are context only, not retroactive simulation inputs.

| Player | Current FV | W7–14 active sample | Mean LOG pts in those games | Half TD weights + trim two | Review |
| --- | ---: | ---: | ---: | ---: | --- |
| Carnell Tate | 3,308 | 5 | 19.04 | 13.13 | Biggest active rookie WR case to review first; W11–14 was sustained, not just a TD spike, although Week 15 was 3 catches for 21 yards. |
| Matthew Golden | 3,111 | 7 | 16.51 | 10.52 | Serious tier-review candidate. Targets averaged 9.14 in the eligible games. Week 15: 4 catches for 38 yards. |
| Ted Hurst III | 864 | 5 | 10.98 | 4.10 | The 92% Week 14 participation and 6/75/2 line flag a stale prior, but his two big TD games heavily drive scoring. This is not a verified price fix. |
| Caleb Douglas | 1,097 | 8 | 9.59 | 7.28 | Already increased 813→1,097 in the prior targeted update. Do not assume another new increase is justified. |
| Malachi Fields | 1,004 | 7 | 7.99 | 4.02 | Average snap share 83.9% but mixed output, including a 140-yard Week 12 and no catches on four targets in Week 14. |

Primary recent sources: [Tate NFL game log](https://www.nfl.com/players/carnell-tate/stats/logs/), [Golden Packers game log](https://www.packers.com/team/players-roster/matthew-golden/logs/), [Hurst NFL Week 15 capsule](https://media.nfl.com/content/dam/communications/football-communications/2026/capsules/Week%2015%20Capsules.pdf#page=9), [Douglas NFL Pro profile](https://pro.nfl.com/players/player/62697), [Fields NFL game log](https://www.nfl.com/players/malachi-fields/stats/logs/2026/). Brock Purdy remains a separate QB tier case; official [49ers Week 15 log](https://www.49ers.com/team/players-roster/brock-purdy/logs/) confirms 327 yards and three touchdowns, not a trade-price estimate.

The live application source for Hurst and Fields still uses a 0.15 raw production input and a “Speculative” modeling role, even though they played substantial snaps. That label is a pricing prior, not a verified NFL depth-chart description. Douglas already has a documented W14 input update. This mismatch explains the review queue; it does not prove that all of these inputs should be replaced at once.

## Two additional failed broad fixes

- **Draft-capital rookie anchor:** among 2,247 mature rookie observations in comparable position/week cells, only four of six calendar-year blocks had lower error. Relative to the existing two-stage score, DB/DL/LB improved 3.06%/2.29%/4.35%, while WR error worsened 3.85%. It did not clear the pre-set football release criteria. Rookie QB cells were too thin for the same test.
- **Extra target-earning or snap-volume term:** exact historical WRs and TEs in their first three eligible years. The two-stage target-earning model uses actual target share divided by offensive snap share, *not* target per route. Extra terms raised WR error 52.18→53.00 and TE error 37.55→38.56, and WR elite order slipped. More role data wasn't enough to justify replacing the guarded model or setting new prices.

The current 2026 forecasts remain ungraded for their two-season outcome. Review the biggest names as individual cases, don't generalize from one rookie year, and don't label market disagreement as confirmed error.

## Independent style check for IDP

[Stats Guy Fantasy](https://statsguyfantasy.com/developers/docs) provides a dated standard-depth, balanced-scoring IDP board. LOG starts eight IDPs and its documented scoring ratio maps to balanced (11.67); that is still not exact LOG scoring. In the current conservative defensive swaps 17 of 23 exact same-position pairs favored the new ordering, six favored the published order, and 14 had no comparable pair. Across the four prior non-overlapping decision windows the dated public snapshots favor the proposed original IDP swap 61 times and existing order 38 times. The same matched subset of historical football pairs favored the new ordering 60 vs 39 in the next three weeks. Public date-level ranking metadata uses current positions, so position mismatches are excluded. This is advisory from one outside market, not independent validation of exact dynasty values.
