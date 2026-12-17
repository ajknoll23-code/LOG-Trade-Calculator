# Continuous age FV: midpoint shadow replay

**Development only.** This candidate changes the actual age multiplier in a replay, not the live Trade Desk, production scoring, role or production inputs, position weights, any price override, or a frozen study. No performance or market-accuracy claim is made.

## Change

For an exact-name-matched QB, WR, TE, DL, LB or DB with a valid Sleeper date of birth and consistent integer age, interpolate the existing age factors. Take the old factor for integer age `k` as the midpoint of the age-`k` bin (at `k + 0.5` years). Compute `x = exact_age - 0.5`, then linearly interpolate between existing integer age factors at floor/ceil of `x`. Nothing is refit. The birthday-anchored alternative uses `x = exact_age`. This is separate from frozen Age Curve V2, which proposes new curve parameters. The active RB curve and kickers are out of scope; approved locked values remain exact. Missing/unverified DOB and unmatched rows are outside this test, not repriced.

## Fixed-cohort replay (2026-12-17 UTC)

| Candidate | Changed FV / 331 | Up / Down | Moves ≥250 FV | Largest move |
| --- | --- | --- | --- | --- |
| Midpoint | 156 | 88 / 68 | 2 | 490 |
| Birthday | 152 | 90 / 62 | 19 | 1,017 |

The midpoint reduces the one-time impact while removing birthday cliffs. Holding all non-age inputs fixed, Zack Baun's old birthday move is **4,810 → 3,755**; the midpoint path is approximately **4,286 → 4,283** on those same dates. On the current as-of date, the candidate gives Baun 4,320, Myles Garrett 5,283 (was 5,494), and Carson Schwesinger 5,014 (was 4,887). Dak Prescott, Nico Collins, and anchored Fred Warner stay unchanged in this replay.

These numbers establish a mechanical improvement, not better predictions. Before production, the same implementation must preserve manual scenario ages, fall back cleanly without DOB, and agree across Trade Desk, generated free-agent values and Team Utility; then check actual-board and representative trade impact.

## Reproduce

From this branch with the two inputs unchanged from production commit `b5585ecfcb597be04762cdc8185c21455b59a7f1`, run `node research/continuous-age-fv-replay/replay.cjs`. Or pass paths to the exact `index.html` and `data/league_rosters.json` blobs as the two arguments. It checks Git blob identity, verifies that old integer valuation reproduces live values for every included asset, and emits summary and candidate rows to stdout. No dependencies, site changes or external data writes.
