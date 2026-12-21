# Do sustained Year 2 receiver opportunities forecast Year 3?

**Promising for monitoring WR breakouts, not for repricing.** Fit fixed position-score models on 2014–17 drafted WR classes. Then score 159 separate 2019–23 drafted WRs from exact NFL GSIS identities, beginning just after Week 14 of their second season. The predeclared group is 37 receivers with at least five stat-bearing Year 2 weeks, at least 3 targets per recorded game, and an increase of at least 1 target per recorded game from their rookie year. These are historical stat-bearing weeks, not a complete independent active/inactive roster receipt. Full outcome-season coverage is checked; no subsequent receiving production contributes zero actual points rather than missing data imputation. Model shapes use a fixed ridge penalty and common log scale; LOG-style archived scoring is approximate. Half PPR is an independent scoring sensitivity on the same underlying football games.

| Held-out Year 3 absolute-points error | All 159 | 37 breakouts |
| --- | ---: | ---: |
| Current-season scoring | 46.44 | 87.25 |
| Recent-season scoring | 43.03 | 77.86 |
| Current plus rookie-year scoring | 42.34 | 74.18 |
| Sustained opportunities (current + early/late targets + rookie volume) | **42.28** | **72.33** |

In the breakout subset, sustained usage improved next-season error by 14.92 points over current-season scoring alone (class-bootstrap interval −19.31 to −10.55). Against the stronger scoring-only model with recent games, the difference was −5.53 (−10.83 to −1.53). **The relevant harder comparison** against current plus rookie-year scores was only −1.85 (−4.18 to +0.31). It lost that comparison in the 2019 and most recent 2023 class. The half-PPR result was similar. Across all players the sustained model's ordinal ranking error was 16.20 percentile points versus 15.26 for the recent-scoring model; only the selected subgroup improved in ranking against that recent model. Weeks 15–17 favors simpler recent scoring. This is not a validated new dynasty formula, and no values moved.

## Dated next check

The frozen 2027 research file records all 31 eligible 2025 draftees using 2026 NFL stats through Week 14 only. Matthew Golden qualified (44 rookie targets; 121 through Week 14 of Year 2), but the forecast is a historical production proxy, not a live lineup projection, market value, or recommendation to buy. Don't judge the methodology from one player. Check all frozen rows, both LOG-style and half PPR, after the complete 2027 NFL season with no refitting. Keep the failed ranking and calibration results visible.

Inputs: [historical player stats through 2024](https://github.com/nflverse/nflverse-data/releases/tag/player_stats), [2025 and 2026 weekly stats](https://github.com/nflverse/nflverse-data/releases/tag/stats_player), [NFL draft receipts](https://github.com/nflverse/nflverse-data/releases/tag/draft_picks). Save the public files as YYYY.csv and draft_picks.csv; run `python evaluate.py DIRECTORY log` or `half`. Reproduce the frozen files with `--freeze-2027`. No provider's market inputs were used. Launch-time note: data was captured Dec. 21, 2026 UTC; we did not pretend this was a pre-Week-14 file. The target is the future 2027 season.
