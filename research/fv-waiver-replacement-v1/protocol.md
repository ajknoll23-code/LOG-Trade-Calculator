# LOG waiver replacement Fair Value challenger V1

Research only. Do not change the calculator's prices, package math or roster
logic. This is a weekly production diagnostic, not a dynasty valuation
release test or a market-price calibration.

## Historical replay plan

- Run completed 2026 Weeks 1–14. Use Weeks 1–9 as the development/coverage
  block, keep Week 10 as a gap, and report Weeks 11–14 separately as the
  chronological holdout. Do not tune after observing that last block.
- Cut off receipts at the first official kickoff of each week. Use the
  latest earlier archived raw Sleeper weekly forecast, dated LOG roster
  snapshot, and historical model FV freeze, each at most seven days old.
  Apply only complete roster moves with effective Sleeper times between the
  snapshot and kickoff. Positions are the pregame projection's primary
  position; model and roster identities must agree exactly wherever joined.
  No modern rosters, quotes or future stats may select historical players.
- QB/RB/WR/TE form the offense cohort; DL/LB/DB form the defense cohort. No
  kickers or draft picks. The evaluation cohort consists of then-rostered
  players with a positive weekly forecast and an unambiguous historical FV.
  This measures a paired overlap cohort, not all players or injury cases.
- Pick the highest forecasted available player at each position at kickoff
  (ties: exact Sleeper ID), excluding every roster slot including IR and
  taxi. A replacement is hypothetical, not guaranteed after locks or
  competing claims. Require at least five positively projected, unrostered
  candidates, and also display the third and fifth as depth checks.
- Challenger = player weekly forecast minus that position's selected
  replacement forecast; no clipping negative values. Baseline = historical
  deployed FV ranking in that week's model snapshot, not today's board.
  Also compare unadjusted weekly projection to isolate the effect of the
  waiver subtraction from simply using a current-week forecast.
- Target = actual weekly LOG points minus actual points of the same
  replacement chosen before kickoff. Use verified complete score feeds and
  LOG weights, with independent rostered-player totals as a scoring check.
  Never pick a new replacement after seeing scores. Require raw game
  participation/completed feed coverage; count a player with a verified team
  game but no score as zero only when scoring evidence supports it.
- Primary metric: average weekly Spearman rank correlation across positions
  within each group, using the same players for every method. Report every
  included week and per-position results. Within one position, subtraction
  is a constant and cannot improve order over raw weekly projections;
  the key challenger comparison is cross-position. This is a descriptive
  replay; repeated players and only four holdout weeks preclude a reliable
  generalization interval or a deployment decision.

## Price-release gate (not part of this replay)

A weekly predictor is not a dynasty-price model. Use the current frozen
quotes as the prospective incumbent and register an age/availability-aware
multi-season challenger before evaluating it. Require timestamped pregame
availability receipts and nonoverlapping future blocks including a later NFL
season. Test realized contribution over both short and season-plus horizons,
separate offense and IDP, and compare to both incumbent FV and raw projections.
No automatic reprice on rank correlation, one-season or partial-history
success. The independent price/usage validation must be reviewed first.
