# RB/WR small-sample efficiency: controlled backtest

Research only, no new FV prices. Isolate per-opportunity efficiency,
the component that should be less sensitive to a few good plays. This is
not an exact replay of historical LOG FV: the comparison is a matched
efficiency-term experiment with age, role, and the workload inputs fixed.

## Locked design

- Data: nflverse weekly regular-season player statistics only. Use the
  existing LOG offensive weights as a single comparison ruler; every
  historical season uses the same scoring. Include rushing/receiving
  volume, yards, touchdowns, two-point conversions, fumbles lost, and the
  noncumulative 100/200-yard bonuses. Exclude unrelated plays and stats
  not attributable to a carry or target. Use exact NFL player IDs.
- Origin: end of Week 6. Define position from early-season stat rows
  only; exclude conflicting early eligible position labels. Eligible
  players have >=15 early carries plus targets; **15–50** is the primary
  small-sample group. No early-opportunity input may read Week 7 onward.
- For each position and separately for carry points and target points,
  pool the prior three completed seasons to get a trailing league rate.
  Fit a single pseudo-count per position to smooth each route towards
  its trailing league rate: (observed points + k × prior rate)/(attempts
  + k). Use k in [0, 5, 10, 25, 50, 100], ties use the smaller k.
  Choose k by minimum mean absolute future residual per opportunity in
  the small-sample cohort of 2014–2021. Test 2022 unchanged as an
  intermediate check, then the untouched 2023–2025 final block.
- A predicted player's efficiency lift is the weighted average of each
  route's rate minus its league prior, using the player's **observed
  early opportunity mix**. Compute the realized lift by subtracting
  expected points at league priors using the **realized** mix, then
  dividing by actual opportunities. Predictions never use future mix.
  This keeps a change in carries versus receiving work from masquerading
  as better efficiency. The pure prior (=zero lift) and the untreated
  W1–6 rate are comparison baselines. All three use the same workload.
- Primary error is mean absolute future lift per opportunity. Primary
  breakout classification uses a threshold of +15% of the player's
  Week 6 mix-weighted league rate, for anticipated and realized lift.
  Require >=25 actual future opportunities to label those outcomes;
  separately report initial eligibility, exclusions, and total points
  over the rest of the year on all eligible early players, including
  no-workload outcomes. The shared simple workload projection is early
  opportunities per calendar week × remaining NFL weeks; this is a
  sensitivity check, not a recommended workload model.
- Secondary alert comparison: choose the same number of alerts as the
  raw method emits at its fixed threshold each position-season, then
  compare true/false counts. Alert ranks use predicted lift divided
  by prior rate. Ties use exact player ID. Report equal-volume results
  in each final season as well as pooled; this tests whether the
  challenger ranks breakouts better, not merely whether it is quieter.

## Decision screen

For each position independently, require at least 5% lower primary
error versus the untreated rate and no worse than the league-prior
control; equal-volume false alerts must fall at least 10% pooled with
no drop in true alerts. Also require a fixed-threshold recall decline of
no more than 5 percentage points, and improvement in at least two of
three final seasons. Show gate outcomes even when the candidate fails.
No adjustment to today's FV, no definitive dynasty claim from
production alone, and no tuning against the final block. A passing row
would justify a research-only quote replay, not automatic repricing.
