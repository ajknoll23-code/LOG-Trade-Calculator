# LOG QB role advisory (draft, display-only)

This is a standalone three-team-game **primary-snap outlook**, not a lineup guarantee or a dynasty valuation. It does not read or write FV, market prices, picks, package math or league lineups. It is not linked into the live calculator. The preview shows no current QB estimates without a dated receipt.

## Waiver-time check
The cutoff is Tuesday 21:00 Pacific, per LOG settings and the visible batch on recent Wednesdays at 05:06–05:07 UTC in standard time (04:06–04:07 UTC in daylight time). A player-specific hold or rerun does not extend this conservative common cutoff. Week 16 cutoff: December 22 at 10 p.m. Arizona (December 23 05:00 UTC). Freeze no more than 45 minutes before the cutoff, never after. Sidelined, practice-squad, injured, no-longer-matching, ambiguously linked, unlisted, or stale-chart players are withheld. No late cutoff substitution.

Fit the two group means using only outcome windows ending before the decision. Test two chronological holdouts, take paired MAE against previous measured primary QB, and bootstrap by club to preserve repeated observations. Count missing/unfinished labels separately; a player in a game with no uniquely measured primary QB is not a zero. A primary-QB game means at least 50% of team offensive snaps for a unique identifiable quarterback. A bye is not a team game.

| Held-out weeks | Candidate / incumbent MAE | QB-player origins | Club-cluster 95% interval for paired candidate minus incumbent |
| -- | -- | --: | -- |
| 6–8 | 0.414 / 0.527 | 228 | −0.185 to −0.057 |
| 9–12 | 0.503 / 0.608 | 318 | −0.167 to −0.060 |

Earlier block: 81 of 84 scheduled team origins scored; three lacked a unique measured primary outcome, and six listed-player origins had no stable mapping. Later block: 110 of 116 scheduled team origins scored; six three-game windows ran past the source outcome cutoff, and six listed-player origins in mature charted windows lacked stable mappings. Improvement held for QB1 and other listed QBs on both blocks. The two tests are from a single season and some outcomes overlap. Retrospective health/claimability is not measured with today's statuses. This is a candidate for a prospective cycle, **not a release gate for dynasty numbers**.

## Reproduce
Fetch the permitted public nflverse and official Sleeper sources into private scratch. Do not commit raw provider data or owner rosters.

- Games: https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv
- Depth: https://github.com/nflverse/nflverse-data/releases/download/depth_charts/depth_charts_2026.csv.gz
- Weekly crosswalk: https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.csv.gz
- Snaps: https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_2026.csv.gz
- Current injury/status and exact Sleeper ID evidence: https://api.sleeper.app/v1/players/nfl
- Waiver semantics: https://support.sleeper.com/en/articles/3242468-after-game-waivers-custom-daily-waivers

```sh
python -m unittest discover -s research/qb-rotation-advisory -p 'test_*.py'
python research/qb-rotation-advisory/qb_advisory.py replay --games games.csv --depth depth.csv.gz --rosters rosters.csv.gz --snaps snaps.csv.gz --through 14
python research/qb-rotation-advisory/qb_advisory.py freeze --games games.csv --depth depth.csv.gz --rosters rosters.csv.gz --snaps snaps.csv.gz --players players.json --week 16 --through 15 > week16-receipt.json
python research/qb-rotation-advisory/qb_advisory.py grade --rosters rosters.csv.gz --snaps snaps.csv.gz --receipt week16-receipt.json
```

Freeze only after refreshing official Sleeper status contemporaneously; the local freshness check is an operator guard, not cryptographic proof of network retrieval. The output includes per-input SHA-256 and the actual capture time. If a source is unavailable, no qualifying forecast is made. Grade after all three team games are recorded, reporting unknown windows and eligible coverage as well as error. Do not replace a missed freeze with later chart data. An early example can be built with a synthetic receipt, but it must not be presented as a live QB recommendation.
