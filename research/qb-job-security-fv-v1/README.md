# Next-season QB job security: no change to Fair Value

**Decision: Do not promote this role term.** The challenger added late-season
starting work and prior-year job tenure to ordinary role buckets. It improved
the bucket model slightly but lost to the simpler practice of carrying forward
last season's start share. No price, model code, or live page changed.

## Held-out results

1,035 development QB player-seasons (outcomes 2005–18); 566 chronological
holdout QB player-seasons (outcomes 2019–25), including 554 with valid paired
scoring evidence. Lower average absolute error is better. Both starts and
points use a 17-game equivalent to account for the schedule expansion.

| Method | Next-season starts MAE | Next-season QB points MAE |
|---|---:|---:|
| Carry forward prior season's start share | **3.29** | **63.58** |
| Calibrated role buckets only | 3.69 | 67.17 |
| Add late-season starts + prior tenure | 3.60 | 65.93 |

The 0.09-start improvement against buckets missed the required 0.50.
The challenger lost to carry-forward in both chronological blocks on
both metrics. Relative to the bucket model, its estimated whole-season
resampling interval was approximately −0.11 to −0.06 starts of error,
descriptive only with seven holdout seasons. Brier error for starting
at least half the season improved slightly, .1280 to .1252, vs buckets.

The underlying point forecast uses the same prior per-start efficiency
under all three methods. We compared next-season starter-game offensive
QB points under the LOG weights for covered fields; this isn't a total
fantasy-point forecast including relief work. In 119 comparable official
2026 LOG player-games, all mapped stat scores matched within .01;
111 also matched the full total. The other eight differences were
exactly accounted for by categories intentionally outside the QB proxy,
such as tackles on turnovers. 2026 did not enter the model or holdout.

## Data audit that mattered

The nominal [nflverse schedule](https://github.com/nflverse/nfldata/blob/master/data/games.csv)
did not reliably identify 2024–25 starters. Exact team/week
[Sleeper](https://docs.sleeper.com/) games-started receipts changed
38 labels in 2024 and 9 in 2025. Sleeper was missing one 2025 slot;
the [official NFL gamebook](https://static.www.nfl.com/image/upload/v1767612378/gamecenter/f95ae036-311e-11f0-b670-ae1250fadad1.pdf#page=1)
confirms Aaron Rodgers started Pittsburgh's Week 18 game. Both seasons
now account for all 544 team-game slots. Pre-2024 schedule assignments
were not independently verified one at a time. Six total historical
starter games in the weekly stats did not join; paired scenarios with
incomplete player-level score joins were excluded from the points test.
See [nflverse player stats](https://nflreadr.nflverse.com/reference/load_player_stats.html).

## Reproduction

At repo root, keep the identity cache from
`6e6f348ca20a171c0765c97097495b7f63b44eb1` for exact reproduction.
Use the receipt names and SHA-256 fingerprints in [results.json](results.json).
Download to a scratch directory using `fetch_inputs.py`; it rejects changed
inputs by default. Rerunning against amended sources is not the same study.

```sh
D=research/qb-job-security-fv-v1
git show 6e6f348ca20a171c0765c97097495b7f63b44eb1:data/players_cache.json >/tmp/qb-identity.json
python "$D/fetch_inputs.py" /tmp/qb-receipts
python "$D/test_study.py"
# The report keys the cache digest by basename; preserve the original name.
mv /tmp/qb-identity.json /tmp/qb-receipts/players_cache.json
python "$D/study.py" --inputs /tmp/qb-receipts --sleeper-cache /tmp/qb-receipts/players_cache.json --out /tmp/qb-replay.json
cmp "$D/results.json" /tmp/qb-replay.json
```

The holdout does not compare this to historical **LOG FV**. Those years
lack contemporaneous LOG prices; the comparison isolates the job term.
Nor does it cover never-started QBs, use offseason contracts, or evaluate
multi-year dynasty returns. If pursued later, start from prior starts and
test whether actual, timestamped offseason depth and contract information
adds value on a fresh holdout. Do not tune this failed challenger on
2019–25 and call the result out-of-sample.
