# Veteran QB bridge stress test

The frozen Week 14 retrospective distinguishes two questions: how much of the **next three NFL games** the quarterback is likely to play for today's team, and how much NFL starter-like work he may have **next season on any team**. Kirk Cousins is an example of why these cannot be inferred from one low dynasty quote. Neither outcome is a validated trade price.

Prediction cohort: rostered QB, age at Week 14 at least 32, documented exact PFR identity and NFL date of birth, and at least one majority-snap game in the prior or current regular season. Roster team and status as of Week 14. Numbers are majority-offensive-snap games, not credited starts; bye weeks do not count. Require all relevant games covered by both teams' snap rows; absence on the next season's fully covered schedule means no majority-snap game on either team. Train 2013–18, hold out 2019–25 (2019–24 for next-year labels); the 2026 W14 cases are projection-only.

| Non-overlapping question | Held-out cases | Best simple baseline MAE | Role + age + roster MAE |
|---|---:|---:|---:|
| Subsequent three games for current team | 108 | **0.134** share (four most recent team games) | 0.280 |
| Next regular season, any team | 94 | **0.209** share (this season through Week 14) | 0.284 |

Those are errors in share of games, not points. Season-level paired 95% intervals for age-binned model minus the strongest simple approach are +0.099 to +0.200 on the short horizon and +0.032 to +0.106 on the following-year horizon. The more complicated rule also lost in the older 35+ cohort and when redefining a majority-like starter game at 50% or 60% of snaps. Kirk Cousins met the 55% threshold in all four of his most recent eligible team games. Use recent work and weekly Lineup Impact for immediate help; the study does not prove Cousins will start next year, and automatic dynasty repricing was not approved.

The underlying game totals are verified against the official schedule; 2022 has 271 regular-season games after the Buffalo–Cincinnati cancellation. Current share is capped at 100% to handle players who changed teams and played one more game after differing bye weeks. Primary inputs: [PFR snap counts via nflverse](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts), [weekly NFL roster history via nflverse](https://github.com/nflverse/nflverse-data/releases/tag/weekly_rosters), [NFL schedule via nflverse](https://github.com/nflverse/nfldata/blob/master/data/games.csv). Raw files are not committed. Save into the same directory as `sYEAR.csv`, `rYEAR.gz` and `games.csv`. Run `python evaluate.py DIRECTORY .55` for the primary case.
