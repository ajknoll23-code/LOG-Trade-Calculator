# Week 14 QB case review: Bryce Young without a role label boost

**Recommendation: take Bryce into a bounded review, not a live update.** Week 14 evidence supports raising his published 3,946 FV independently of the “Elite” change. Working band **4,210–4,350**, with a mechanically reproducible **4,259** production scenario. This is a review interval, not a confidence interval or an accepted trade. Near the conservative end keeps him by C.J. Stroud's existing 4,221 quote; if both are recalibrated, do not interpret a stale Stroud price as a ceiling.

## Opportunity and production are different

Frozen Week 14, exact Sleeper QB identification: Bryce played at least 55% of offensive plays in all 13 Carolina team games. Across those games, he recorded 97.0% mean snap share, 99.0% mean team dropback share and **19.39 LOG points per game**, up from 14.62 in 16 majority-snap games in 2025. His post-interception tackle in Week 8 was included, not confused with a QB passing-stat miss. NFLverse/PFR cross-check reproduces all 13 archived official Sleeper Week 1–14 game scores within 0.01 LOG point. All ten illustrative QB cases reconcile 118/118 observed 2026 game scores within 0.01. The Carolina Panthers [exercised his 2027 fifth-year option](https://www.panthers.com/news/panthers-pick-up-the-fifth-year-option-on-quarterback-bryce-young-s-contract?mm-view=app), which corroborates QB1 runway; a contract is not a guarantee of starting. The [340-yard four-TD Cincinnati game](https://www.panthers.com/news/bryce-young-turns-in-latest-mvp-level-performance-keeps-making-it-about-others-panthers-clinch-nfc-south-playoffs) is Week 15 context only and did **not** enter the incomplete-slate comparison.

**Frozen rule:** project majority-snap-games from a fixed 70% current and 30% prior team-game participation rate, separately blend per-majority-game LOG points with those weights, and multiply. Remove the current two highest scores in one stress; half rushing/passing TD scoring in another, comparing to a prior season scored the same way. Both preserve the signing direction, and use the weakest ratio for a shadow reprice. Use the square root of that ratio and cap the movement at 12%, matching the earlier broad repricing guard for sensitivity only. No depth-chart label, age premium, actual trade outcomes or vendor rank enter this rule. Week 14 Bryce's projected ratio to prior-only is 1.2825; without his two best games 1.1651; with half TD credit 1.2877. The smallest gives +7.94%, yielding 4,259. The points model includes observed majority snaps, not guaranteed starts. The mapping is not calibrated to what managers pay.

## Close QB comparisons

| QB | Fully observed 2026 W14 LOG PPG | Mean dropback share in active games | Live LOG FV | Separate numeric stress (not live) | FantasyCalc same-format QB rank |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bryce Young | 19.39 | 99.0% | 3,946 | **4,259** | 15 |
| C.J. Stroud | 21.17 | 99.3% | 4,221 | 4,728 | 9 |
| Tyler Shough | 17.91 | 99.6% | 4,278 | 4,791 | 22 |
| Sam Darnold | 14.93 | 90.2% | 4,434 | 4,080 | 23 |
| Cam Ward | 17.36 | 99.8% | 3,150 | 3,528 | 14 |

Shough's model jump mostly reflects moving from 9 to 11 majority games, not higher conditional PPG. Current [same-format FantasyCalc](https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=0.5) differs in ordering from [current LOG](https://ajknoll23-code.github.io/LOG-Trade-Calculator/): Bryce is QB15 versus QB22. [KeepTradeCut](https://keeptradecut.com/dynasty-rankings/players/bryce-young-1456) recent indexed same-format capture showed QB16. Treat outside rank as cross-reference, not an independent validation of LOG values or a common price scale. Stroud's season and market rank are stronger; Shough's smaller prior opportunity set and external position are why it is risky to reprice him off the formula alone.

## Historical test and release gate

Paired W14 snapshots → points earned in the next **complete** season. Exact unique PFR ↔ GSIS, regular-season completed game coverage, at least 6 prior/8 current majority-snap games; current recency ≤2 weeks; no multiple club snapshots or known majority-snap/stat join gaps for enrolled quarterbacks. A no-QB-row outcome on the fully scored following-year slate counts as zero observed QB production. Cohort is established incumbents, not all QBs (no rookie or injured starter inference). The comparison evaluates the historical forecast, not the dollar mapping.

| Origin → outcome | QBs | Prior-year-only pair order | 70/30 blend |
| --- | ---: | ---: | ---: |
| 2021 → 2022 | 20 | 60.0% | 65.8% |
| 2022 → 2023 | 22 | 56.1% | 63.2% |
| 2023 → 2024 | 17 | 70.6% | 77.2% |
| 2024 → 2025 | 20 | **75.1%** | 72.5% |

Pooled +4.17 percentage points for the blend; four-season resample sensitivity −0.53 to +6.87 pp. With the latest full holdout worse and recurring players across years, this is not release evidence for a mass QB update. Even muted scoring or trimmed forecasts are football diagnostics, not accepted trades.

**Native end-to-end pricing only:** 4,210, 4,259 and 4,350 each replay the public formula with exactly one numeric raw-input change and the unchanged “Every-Down” label. The actual `submitTradePlayerQuote` path gives exact canonical ID 9228 on both the static and loaded board. All other 660 loaded values, owner pins, unchanged position/age inputs and all 54 hypothetical pick tiers are preserved. Price 4,259 is QB20 on the unchanged rest of the board. For pick context, 2027 early second = 3,817, late first = 4,658, 2028 late first = 4,112, mid first = 4,482.

**Package guard:** 384 of 11,327 deliberately value-near synthetic Bryce 1-for-2 offers toggle package application at 4,259. For Devin Bush (4,152) + Divine Deablo (3,481), changing Bryce 3,946→4,259 causes the package to turn on, making the adjusted figure 6,583 and changing Strong B→Slight B. This does not estimate the incidence in real trade offers. It explains why mechanical correctness alone does not justify release. Keep the QB file review-only until the package discontinuity is assessed and complete Week 15 can confirm direction.

## Reproduction

On the review checkout containing this directory, acquire [calendar](https://github.com/nflverse/nfldata/blob/master/data/games.csv) as `games.csv` and [crosswalk](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv) as `identity.csv` in SOURCES. The evaluation reads nflverse weekly player-stat and PFR snap data by season, without writing app files. The public calculator checkout MAIN must pin `621384bc79e47c7fae27e2c8269ca8b3b54c2541`. From the project root:

```bash
node research/fv-bulk-reprice-dec21/full_quote_capture.cjs MAIN QUOTES --replay-at 2026-12-21T06:29:00Z
python research/fv-qb-measured-review-dec21/evaluate.py . SOURCES QUOTES > football-replay.json
python research/fv-qb-measured-review-dec21/test_evaluate.py
node research/fv-qb-measured-review-dec21/native_replay.cjs MAIN 4210 4259 4350 > quote-replay.json
```

Provider rankings and file hashes can differ if the underlying public inputs are republished. The two committed receipts are the audited runs, not feeds loaded by the site.
