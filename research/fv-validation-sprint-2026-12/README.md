# LOG Fair Value validation sprint

**Decision: no live price changes.** A distinct IDP production signal
passed its historical component screen for LB and DB and has been frozen
for forward testing. It did **not** establish a better dynasty price.
No payout, roster, valuation code, or existing frozen experiment was
modified.

## The signal that held up

Sacks, interceptions and passes defended are scored as they are in LOG,
but a high or low rate on limited snaps is pulled partway toward its
position average **when forecasting future production**. We never deduct
from points already scored. Keep tackles and all other features fixed.
The fitted version used 800 pseudo-snaps, the top of the declared training
grid; at 400 actual snaps, the formula trusts the measured splash rate one
third and the position average two thirds. This is not a finding that
800 is uniquely correct.

| Position | Historical rate error, raw → damped | Rated observations | Held-out rank correlation, raw → damped | Same-size top-quartile hits |
|---|---:|---:|---:|---:|
| DB | 2.699 → 2.312 LOG points / 100 snaps (−14.4%) | 325 | .231 → .301 | 30 → 35 of 82 |
| LB | 2.620 → 2.396 (−8.6%) | 215 | .684 → .720 | 26 → 27 of 54 |
| DL | 2.440 → 2.070 (−15.2%) | 293 | .429 → .416 | 34 → 34 of 74 |

The historical holdouts have non-overlapping outcome years (2022–23 and
2024–25). Rate gains held in both blocks. Player-cluster intervals on
paired rate error excluded zero for LB and DB, conditional on these
seasons. But total two-season points error improved by only **0.08 DB /
0.41 LB points**, with intervals spanning zero, and DL worsened slightly.
The repeat-high diagnostic had only **8 DB and 10 LB** player-seasons,
so it is not a basis for a separate playmaker exception.

As an extra check, the same fitted blend on a 2025 anchor improved
full-LOG points-per-snap error in both 2026 halves. Through W14, DB
**3.318 → 3.125**, LB **5.240 → 4.839**. This 2026 data was not used
to fit smoothing. Those results are rates among players with at least
200 observed defensive snaps, not an estimate of future playing time. A [pure position prior](idp-pure-prior-results.json)
also beat the raw rate; it was better than the 800-snap version for 2026 LB
full-score error and for historical DB rate error (but not historical DB
total-score error). The direction is more secure than the amount of damping.
Splitting [corner versus safety](idp-role-results.json) slightly improved
DB pooled rate error but worsened corners, so the frozen test stays broad.
The exact [forward receipt](idp-forward-freeze.json) freezes **339**
LB/DB forecasts (197 DB, 142 LB). The baseline and challenger use the
same role and tackles; no price is recorded. The [current quote coverage
audit](idp-quote-coverage-results.json) matches 137 of 173 current LB/DB
quotes, using a direct current GSIS ID or a unique exact full-name and
birth-date bridge. Conflicting and unlinked records remain out. The first wholly untouched LOG weeks are
16–17, a pipeline check only, not a release decision. The
[checkpoint scorer](score_forward_idp.py) refuses any result with unfinished
games, incomplete snap or stat receipts, or post-kickoff predictions. No
results have been claimed for those future weeks.

Sources: [nflverse / PFR snaps](https://nflreadr.nflverse.com/reference/load_snap_counts.html)
and [Sleeper regular-season stats](https://docs.sleeper.com/). Direct
nflverse tackle columns did not reconcile against the LOG box scores, so
the analysis uses raw Sleeper tackle/splash categories instead. Mapped
raw scoring plus the untouched categories reproduced **804/804 official LOG
player-game totals** exactly. Rare incomplete historical joins were cut
rather than treated as zero; a player with no future defensive snaps can
still contribute zero availability-inclusive production.

## What else was tried

| Idea | What the held-out evidence says |
|---|---|
| [Sample-size ranges](interval-results.json) | RB interval score improved 0.6%; WR worsened. Neither cleared the 3% bar. |
| [Continuous age](long-horizon-results.json) | WR two-year error fell 48.91 → 46.82 in both blocks (4.3%, vs. a 5% gate). RB worsened vs the present curve shape. |
| [Age robustness and WR quote risk](age-robustness-results.json) | Paired WR uncertainty still spans no improvement. Full application would move 74/127 exact WR shadow quotes >10%, including out-of-domain young players. No rollout. |
| [Availability/role persistence](long-horizon-results.json) and [late workload](workload-results.json) | Neither improved the two-year points proxy reliably with other terms held fixed. |
| [Position weights](position-results.json) and [a quarter step](position-quarter-results.json) | Full bridge improved pooled ordering 1.40 percentage points but moved 356/660 quotes >10%, and lost DL/WR and DB/WR pair quality. The smaller step was mathematically safe (zero >10% moves), but gains of 0.67/0.78 points in the two week blocks missed the 1-point gate. |
| [Exact NFL draft slot](rookie-results.json) | Rookie RB error improved 4.8% vs round buckets, just short of the 5% gate. WR ordering did not improve. |
| [Actual pre-trade evidence](trade-coverage-results.json) | 27 trades reconcile to the league archive. Ten have valid pre-trade numeric receipts; none are player-only. No actual-trade calibration fit. |
| [Registered production variant](production-shortlist-results.json) | The retrospective no-FantasyPros shortlist gained .026 then .014 in production rank, below the .02 requirement in the second later block. The fixed reference also regressed for DL. |
| [Quote drift](quote-drift-results.json) | 2,213 matched quote observations share only three distinct endpoint dates. It describes how often the model changes its own price, not price accuracy. Existing envelope semantics stay unchanged. |
| [League-vote blend](market-results.json) | Exact archived bytes restored the V2 robustness field not retained in compact snapshots. A fixed 15% bounded vote blend gained only .001–.007 in future-points rank across three windows, below .02. No MV vote source or price was changed. |

## Reproduce and evaluate next

[Protocol](protocol.md), [fixed public-source digests](receipts.json),
[mathematical and safety tests](test_sprint.py). From a checkout of this
research branch with the original embedded base artifacts
(commit `6e6f348ca20a171c0765c97097495b7f63b44eb1`), run:

```sh
python research/fv-validation-sprint-2026-12/verify.py \
  --receipts /tmp/log-fv-sprint-receipts --download-missing
```

This refuses corrected/mutated bytes when exact replay is requested;
the 63 source receipts themselves are not committed. Research figures
do not automatically pass a live-FV deployment gate, and comparisons
reuse some players and seasons across model ideas.

Before allowing the IDP signal to move prices, compare the frozen
component to the **current exact FV model**, not just a raw per-snap
baseline. Check full LOG production above a realistic replacement,
rank impact, role and availability controls, no double-counted splash
categories, and all current quote identities and owner overrides. A
clear improvement on later untouched evidence and a bounded quote
preview are both required.
