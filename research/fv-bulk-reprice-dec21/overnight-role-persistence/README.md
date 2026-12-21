# Role persistence without a label or a price

A snapshot reports what a player did. To estimate another high-workload game, test a probability trained on earlier NFL seasons rather than using “Every-Down” as a proxy. This does not predict a player's employment a season from now and is not a price term.

Public nflverse/PFR snaps from 2018–22 train fixed empirical rates. 2023 is a diagnostic, with 2024 and 2025 separate untouched evaluation seasons. Byes are absent from the window. Missing whole-club game coverage fails the fixture join. Include players with positive unit snaps in their last three team games and a stable historical PFR position. A future team game without that athlete's unit snaps scores zero for contribution to the existing team; that says nothing about why. Target: 70% of team snaps in the next game, or in a majority of the next three. No team news, evaluation-year outcomes, subjective role tags, picks, or prices enter the training inputs.

Compare a smoothed last-three-hit rate, a stronger same-position/last-three/last-game baseline, and a shrinkage addition using all six recent games, explicit gaps and recent snap variation. Brier score is mean squared probability error; lower is better.

| Outcome | 2024 rows | 2024 Brier baseline → context | 2025 rows | 2025 Brier baseline → context |
| --- | ---: | ---: | ---: | ---: |
| Next game at ≥70% | 12,749 | .10067 → .09807 | 12,644 | .10538 → .10270 |
| Two of next three at ≥70% | 10,419 | .09970 → .09671 | 10,302 | .10106 → .09765 |

Team-season bootstrapped intervals in both years favor the context version on these cohorts. For linebackers specifically, next-three improvement is .00392 in 2024 and .00542 in 2025. The highest probability bin still slightly overcalls persistence, more in 2025 than in 2024. Next-window forecasts at actual lineup time need prospective validation and availability inputs before showing a number. This does not say a 70% snap expectation earns elite scoring or stronger dynasty pricing. Keep it in research and consider a later explanatory cue only.

Reproduce with public NFLverse/PFR games.csv and snap-2018.csv through snap-2025.csv: `python role_persistence_replay.py <public-source-dir> <report.json> [--horizon 3]`.
