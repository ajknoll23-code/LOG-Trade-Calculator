# Does damping small-sample RB/WR efficiency find better breakouts?

**Decision: Do not use the challenger to set dynasty Fair Value or to
trigger breakout alerts.** It forecasted ordinary per-opportunity efficiency
more accurately. It did not identify better breakout candidates at the same
alert volume.

The test keeps age, positional weights and the player's early carry/target
mix fixed. It only varies weight placed on the player's early efficiency
versus the trailing position baseline. Results are a component-level
comparison to the untreated rate, not a historical replay of exact live FV.

## Untouched 2023–2025, rated after Week 6

Small samples are 15–50 early opportunities. Efficiency labels require 25
or more later opportunities. Total-points error includes every eligible
early player, even if later workload was zero. Lower error is better.

| Position | Rated / early eligible | Efficiency MAE, raw / prior / damped | Rest-of-year points MAE, raw / damped | True alerts at equal volume, raw / damped | False alerts at equal volume, raw / damped |
|---|---:|---:|---:|---:|---:|
| RB | 77 / 113 | .269 / .163 / .172 | 35.15 / 34.89 | 3 / 2 | 12 / 12 |
| WR | 192 / 245 | .388 / .283 / .273 | 36.25 / 35.53 | 25 / 24 | 32 / 33 |

Damping reduced average efficiency error about 36% for RB and 30% for WR
relative to the unadjusted rate. The prior alone beat the RB challenger.
The WR challenger slightly beat the prior pooled, but not in 2025 or in
the 2022 check. Whole-season points forecasts improved by less than one
point per player with identical simple workload assumptions.

At the fixed +15% cutoff, RB false alerts fell 12 → 4, but true alerts
fell 3 → 0. WR false alerts fell 32 → 2, but true alerts fell 25 → 6.
At equal volume there were 17 initial RB alerts for each method, with
2/3 unresolved, and 63 initial WR alerts for each, with 6/6 unresolved.
The candidate was quieter, not a better detector.

## Inputs and reproducibility

Eight development seasons selected 50 RB and 100 WR pseudo-opportunities
without touching the late holdout. See the [protocol](protocol.md) and
[results](results.json), which preserve per-season counts and input
fingerprints. Historical stats come from
[nflverse](https://nflreadr.nflverse.com/reference/load_player_stats.html).
For a scoring cross-check, 566 of 569 comparable 2026
[Sleeper](https://docs.sleeper.com/) rows matched the mapped categories
directly. The three differences were exactly explained by fumbles on
plays outside the carry/target component, reconciled for the audit only.
These 2026 rows are not a training or outcome set.

From repository root:

```sh
D=research/rb-wr-efficiency-shrink-v1
python "$D/fetch_inputs.py" /tmp/log-eff-receipts
python "$D/test_study.py"
python "$D/study.py" --inputs /tmp/log-eff-receipts --out /tmp/log-eff-replay.json
cmp "$D/results.json" /tmp/log-eff-replay.json
```

Source corrections after capture may break an exact reproduction. The
receipt helper reports this instead of silently changing the study.
