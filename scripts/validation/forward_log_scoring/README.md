# Exact LOG scoring receipt validation

Read-only calculator-valuation evidence tooling, pinned to the 2026
non-kicker LOG scoring settings. It compares saved individual Sleeper raw
stat rows to league matchup point receipts by stable player ID. It requires
a verified twelve-roster snapshot. Genuine active zeroes are included;
unmeasured zeroes are not imputed. A nonzero receipt without measured
statistics, any mismatch, or a week without a measured pair makes the
runner exit unsuccessfully.

The known legacy translation misses the fields `idp_def_td`, `idp_safe`, and
`idp_blk_kick`. The corrected translation uses exact individual keys and
does not double count generic DST fields or cumulative yardage bonuses.
It does **not** update Sleeper or alter any historic outcome, frozen scoring
script, weekly projections, or live FV weights.

Run from the repository root with Python 3.10+:

```sh
python3 -m unittest discover -s scripts/validation/forward_log_scoring
python3 scripts/validation/forward_log_scoring/replay_log_scoring_receipts.py \
  --league saved-league.json --rosters data/league_rosters.json \
  --stats-dir saved-player-week-stats --matchups-dir saved-league-matchups \
  --through-week 14
```

Put one JSON file per completed week in each directory (e.g. `14.json`).
The stats file is keyed by player ID and the matchup file is Sleeper's
12-row league-matchup array. Nothing in this program downloads or rewrites
input data. The reference December 17 replay verified 5,724 Week 1–14
player scores; 23 legacy misses across 19 players accounted for 123 points,
and the exact-key result had no mismatches or unverified nonzero receipts.
