# LOG Fair Value controlled validation sprint

Research only. Do not change historical fantasy totals, approved anchors,
price formulas, or production merely because a proxy passes.

## A. Small-sample uncertainty, not a price change

Recreate W6 offense efficiency rows using the previous verified receipt
schema. Same point estimate for both methods: fitted constant zero
lift from trailing position/route average (not a projected player price).
Aim for an 80% **future efficiency** interval, not an 80% FV interval.
Baseline = development absolute-error 80% conformal order statistic.
Candidate = same procedure on absolute errors divided by
sqrt(1+35 / early opportunities); multiply the resulting scale by that
player's same factor. Development 2014–2021, separate 2022 check, final
2023–2025. Evaluate all <= or >= 50-number bins, fixed ex ante, using
rated players with 25 future opportunities. Report coverage, widths,
proper interval score (lower is better), and worst subgroup coverage.
Advance per position only if pooled interval score improves by >=3%,
improves in at least two final seasons, coverage is 75–85%, and
small-sample coverage is not worse by more than 3 percentage points.
An 80% coverage claim is not implied for actual FV on this evidence.

## B. Continuous age and workload retention, tested separately

Use annual year-end RB/WR cohorts (>=50 carries+targets in anchor season
and observed at least four offensive opportunity games). Exact nflverse
GSIS birth dates; age as of Dec 31 of that anchor year. No future stats in
features; absent future seasons count as zero, not exclusion of retirees.
Outcome: 65% first future year plus 35% second future year, all schedules
normalized to equivalent 17 team games using games.csv (canceled 2022
team games handled per team when stable, otherwise regular-season nominal
counts). Rushing/receiving points use the same LOG mapped stats as A.

The shared forecast base is a trailing rate: 70% anchor points per
opportunity and 30% prior season when at least 25 opportunities, plus an
estimated fixed position/sample-band future volume learned on development.
Compare four arms independently with training-only absolute-error scale
calibration:
1. No age effect (common base).
2. Current age formula shape: call existing snapshot age functions on a
   neutral Starter role at fixed production = 1.0, interpolate RB exact age,
   use incumbent WR integer age. This is a shape comparator, not a historical
   reconstruction of approved prices or birthday receipts.
3. Continuous age risk: estimate a normalized continuous age multiplier
   from development outcome/base ratios, by two-year age bins, shrink by 20
   neutral observations, bound to [0.70,1.25], then linearly interpolate.
   After age 27 RB / age 29 WR monotone nonincreasing.
4. Workload retention: still no age term; estimate availability from two
   past years' fractions of weeks with an offensive opportunity (a role
   proxy, not injury status), with four pseudo-games at baseline 0.75;
   normalize to factor 1 at 0.75 and bound [0.70,1.25]. This is a separate
   candidate. No multiplying age and availability together.
Development anchors 2014–2018 (targets through 2020), then two
non-overlapping holdout outcome blocks: anchor 2021 (2022–23) and anchor
2023 (2024–25). No selection/threshold tuning against those blocks.
Pass historical rank and price-proxy gate only if pooled absolute points
error improves at least 5% vs both no-age and current shape, no block
worsens vs the strongest comparator, pooled rank correlation is not
lower, and mathematical bounds and post-peak constraints hold.
Additional replication and point-in-time live quote parity would still
be required before any center changes.

## C. Frozen position-weight challenge and release blast radius

Re-run the already registered bridge_50 vs its 2026 frozen incumbent
with the original weekly allocation and target; audit early Weeks 1–7
and later Weeks 8–14 independently at the same fixed thresholds without
choosing a new variant. Report strongest per-position-pair regressions.
Separately apply bridge ratios in-memory to today's exact canonical and
roster-hydrated quote board, preserving explicitly fixed owner prices.
No changes to values on disk. Require >=1 percentage point better
aggregate in both chronological week blocks, no material (2 pp)
persistent major position pairing regression (>=100 comparable pairs),
and no unexplained quote move above 10% as a deployed-price safety
tripwire. This check does not override the standing research-only
approval or prove multi-year pricing validity.
