# Isolated QB job-security challenger

Research only. Do not change Fair Value, package logic, player ranks, or
production. Predict next-season regular-season starts, then test whether
the new role term improves a separate same-efficiency points forecast.

## Cutoff, cohort and targets

- Prediction date is the end of the anchor regular season. Features are
  starts in that season, its last six NFL regular-season weeks, and the
  preceding season. Do not use later contracts, depth charts, injury reports,
  fantasy prices, or today's team/roster. Include a QB if he started in
  either anchor or preceding year. Never-started players/rookies are out of
  scope; retirement after the cutoff is counted as no starts.
- Use GSIS IDs of scheduled QB starters through 2023. Exclude unplayed
  games and require IDs on every played game. Normalize by regular-season
  maximum (16 through 2020, 17 thereafter). First compare forecasts in
  17-game-equivalent starts to avoid a schedule-length advantage.
- Fit exactly once on outcome years 2005–2018. Score unchanged on 2019–2021
  and 2022–2025, and pooled 2019–2025. Do not fit against 2026 or use it as
  a completed target. Test all qualifying QBs, not a hand-picked list.

## Label audit before scoring

The nominal schedule's 2024 starter fields did not reliably join actual
same-game QB stats. For 2024–25, use uniquely matched Sleeper game-start
receipts for the corresponding real team and week; supplement an absent
slot only with the official NFL gamebook. Do not alter the cohort logic,
start cutoff, model, forecast parameters, holdout boundaries or release
threshold. Pre-2024 labels remain the public schedule source and are not
independently verified game by game. Current 2026 stats are used only to
audit scoring-category conversion, not to fit or measure the model.

## Baseline and challenger

- Naive control: carry forward the prior season's start share.
- Primary control: group the prior season's starts into established
  (at least 75%), split (25% to less than 75%), and reserve (below 25%).
  Use development-only average next-season start share for that group.
- Challenger: add two checks to the same group: at least three starts in
  the final six NFL weeks, and started at least half the games in the
  preceding year. Smooth the cell mean toward its control-group mean
  using 12 fixed pseudo-observations. Use the same smoothing for outcome
  probabilities: no starts, some starts but less than half, at least half.
  No tuned age adjustment or changes to efficiency, draft capital, or risk.
- Points companion: the same QB efficiency estimate under both role
  models: prior two seasons' points in games started with six fixed
  pseudo-starts at that player's anchor-season league starter average.
  Multiply that rate by each model's predicted 17-game-equivalent starts.
  Evaluate actual starter-game QB fantasy points normalized to 17 games;
  exclude relief appearances. Use currently published LOG scoring weights
  as a fixed comparison rule for all historical years, only for stats
  whose mapping can be verified. Disclose unmapped fields.

## Gates

Primary loss is paired absolute error in next-season starts. Report Brier
score for half-season-or-more workload, and approximate whole-outcome-
season bootstrap intervals with a fixed seed. To pass this historical
screen, challenger must improve start MAE by at least 0.5 starts pooled,
improve each chronological block, and not worsen points MAE in either
block. A historical pass alone still does not justify repricing: no
point-in-time LOG dynasty quotes exist for these years, this is a
one-season production proxy, and today's QB term may already embed
part of the same opportunity signal. Would require separate forward
validation and no double-counting before a live integration.
