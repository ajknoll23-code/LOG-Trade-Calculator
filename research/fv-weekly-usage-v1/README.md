# Weekly Fair Value overhaul: retrospective challenger and frozen 2027 test

**Research only. No prices, price floors, owner pins, deployment files, or release schedules changed.**

## What the replay found

The test asks: at Weeks 6, 10 and 14, how well could we rank next-season production *within each position*? There are 19,970 held-out player/position/week observations across 2021–24 decision seasons and 2022–25 outcomes. The same players repeat across weeks and seasons; this is not 19,970 independent cases. In the sensitivity restricted to players with eight or more prior-season unit-snap games, there are 12,930 observations.

| Held-out average rank correlation | Prior season only | Weekly LOG production | Production + usage |
|--|--:|--:|--:|
| QB | .546 | .717 | .716 |
| RB | .560 | .713 | .711 |
| WR | .623 | .752 | .750 |
| TE | .641 | .762 | .759 |
| DL | .542 | .689 | .691 |
| LB | .567 | .723 | .720 |
| DB | .551 | .684 | .683 |
| Equal-weight position/season mean | .576 | **.720** | .719 |
| Eight-plus prior games (same fitted models, subset of test only) | .588 | **.715** | .714 |

The middle model beat the preseason-only proxy in all 28 position-season cells, including on the veteran subset. The role model beat the scoring model in only 12 of those 28 cells. DL was the one position where role inputs improved aggregate rank, MAE and top-12 capture, but rank gain was only about .003. Keep snap share and workload trends as context, not as an automatic price change.

Averages give each week equal weight inside a season-position cell. MAE scores are point error on the same rows. Top 12 means overlap with the eventual top 12 in the eligible pool, not a league starter-count assumption. No confidence interval treats repeated weeks as independent observations.

## Controls and limits

- The fixed control uses age plus prior-season points, points per active game and games with positive unit snaps. It is **not** a reconstruction of archived live LOG prices. Those do not exist for the older origin seasons. The middle model adds season-to-date production, recent scoring and time since last observed unit snap. The last model adds offense/defense snaps, team shares of dropbacks (attempts plus sacks), carries and targets, and IDP weighted tackles per snap. It compares up to four qualifying recent appearances within five calendar weeks to earlier usage, shrunk for small samples. It does not treat that recent window as medically verified healthy.
- Separate position and checkpoint Ridge fits use standardization and fixed penalty 20, fit only to data whose next-season label had finished before the forecast season. Birth dates and dual-source exact IDs are stable joins; the study uses no future position, team, stat or depth-chart details as features. A player first needs three positive unit-snap games in one of the two available window seasons. Non-qualifiers and unmapped IDs don't get a projection. The public seasons are retrospectively reconstructed, not real-time archived feed versions.
- Season totals value availability; a player absent from a fully covered next-season stat feed contributes zero scoring production. It is not a prediction of rest-of-season points, future health, years 2–3, pick prices, actual trade prices, or cross-position exchange rates. All games have schedule-matched stat and snap coverage for 2015–25, and 208/208 for 2026 W1–14. Scoring is a **LOG-scored proxy** from mapped nflverse categories and bonuses; rare box-score categories and provider definitions can differ from Sleeper. Injury designations and full route counts are not used.
- This is enough to move from ideas to a frozen test, not from forecasts to prices. A separate dynasty release test must include exact league scoring, longer horizons or durability, position/pick exchange rates, and price replay including protected owner pins. High-volume market data can remain a separate advisory, not a model label.

## Forward comparison to actual prices

`comparison-2026-w14.csv` freezes **527** exact GSIS/PFR/Sleeper IDs with a same-position current calculator quote, across all seven tested positions. It includes the age/prior model, weekly scoring model, usage model, and one fixed 50/50 rank blend between live FV and weekly scoring. This matched set is smaller than the 1,718-player shadow run and the 661-quote public calculator; no estimate replaces a live quote. Purdy was QB13 by live FV and QB6 by the scoring model in the same 60-QB set, at 4,902 current FV. Forecast ranks are not new trade prices. The prices were replayed at 2026-12-21 02:56 UTC against parent commit `c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2`; model inputs stop at Week 14.

To score the frozen paired comparison once 2027 is complete, run `python grade.py comparison-2026-w14.csv stats_player_week_2027.csv games.csv`. No change to the four forecasts after freezing. Compare within-position performance against actual FV separately for offense and IDP. The grader refuses incomplete seasons.

## Reproduce

Python 3.12, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17, scikit-learn 1.8.

```bash
bash download_sources.sh /path/to/sources 2026
OPENBLAS_NUM_THREADS=1 python backtest.py /path/to/sources --shadow shadow-2026-w14.csv
python -m unittest -v
```

`receipt.json` lists source-file hashes and position-by-season results. `freeze-receipt.json` holds the matching inputs' hashes; `freeze.py` joins the output to the replayed public FV using the [DynastyProcess player ID database](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv). The executable calculator provided the FV, not platform rankings.

Sources: [nflverse player game statistics](https://nflreadr.nflverse.com/reference/load_player_stats.html), [PFR game snap counts via nflverse](https://nflreadr.nflverse.com/reference/load_snap_counts.html), and [nflverse schedules](https://github.com/nflverse/nfldata/blob/master/data/games.csv).
