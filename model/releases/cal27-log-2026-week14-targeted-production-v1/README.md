# Targeted 2026 Week 14 LOG production refresh

This is a bounded input correction for seven reviewed players, not a new
universal trade formula. All seven were named in the previous audit before
running the model challenger. The changes use verified active 2026 LOG points
and roster-specific replacement, not an outside market feed. It changes
only the listed raw production values. Age curves, owner-approved anchors,
eligibility, pick values, ballots and package logic are unchanged. Existing
saved trades continue to show their saved quotes and warn on changed players.

The candidate was evaluated on completed W7–14 active player-weeks and checked
with a stressed replacement threshold, half-weight non-passing TDs, early/late
stratified resampling and trimmed favorable games. Dillon Thieneman did not
pass the conservative sensitivity and was kept out. Burrow, Daniel Jones,
CJ Allen and other role-horizon cases were not eligible for a durable
production-only correction. A direction confidence in these resamples is
not statistical proof of a player's fair dynasty price.

The ±35% cap applies both to the raw multiplier and to the **actual application
quote** on the reviewed fixture (including age/role interactions). It is
not a cap on normal future FV movement when an age or eligibility input
changes after release. All other modeled prices stay unchanged on the fixture.

Run the release check from the checkout root, using the base commit recorded in
`release.json` and the pinned Dec 17 roster data when testing historically:

```sh
git show 3e37f999bb21fbb9db9fe5255d329be9a6b1fca3:index.html >/tmp/cal27-base-index.html
node model/releases/cal27-log-2026-week14-targeted-production-v1/verify_quote_delta.cjs /tmp/cal27-base-index.html
python3 scripts/maintenance/refresh_repo_derived_state.py --check
python3 scripts/validation/repo_regression_checks.py
```
