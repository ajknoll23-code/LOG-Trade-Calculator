# LOG Fair Value: actual-waiver challenger

**Decision: Keep live values unchanged.** Forecasted points over a waiver
replacement are promising as a separate weekly trade-fit signal. The
evidence does not establish a better dynasty FV formula or a new LB premium.

The challenger subtracts the projection of the highest-projected player
actually unrostered at weekly first kickoff. Its target subtracts the
actual LOG points of that **same** preselected replacement. It is compared
to historical deployed FV and to unadjusted weekly projections on identical,
then-rostered players. The strongest comparison is across positions;
subtracting a constant within a position cannot improve its internal order.

## Chronological results

Mean weekly Spearman rank correlation. Higher is better, +1 is perfect.
Offense here is RB/WR/TE only: no eligible projected waiver QB was available
in the eligible archive, so no QB claim. Counts are **player-weeks**, not
independent unique players.

| Window | Group | Weeks | Player-weeks | Historical FV | Weekly projection | Above waiver |
|---|---|---:|---:|---:|---:|---:|
| Development W1–8 | Offense | 8 | 1,253 | .389 | .533 | .546 |
| Development W1–8 | IDP | 8 | 1,093 | .243 | .230 | .223 |
| Holdout W11–14 | Offense | 4 | 419 | .403 | .539 | .553 |
| Holdout W11–14 | IDP | 4 | 485 | .124 | .224 | .275 |

Week 9 had no projection/model capture within seven days of kickoff.
Week 10 is a gap, carried in the evidence table but not used in either mean.
Week 15 was incomplete when the study was run. Two holdout RB weeks and one
TE week lack a verified replacement outcome; those paired cohorts were
omitted rather than filled with a zero. The raw stat conversion matched
**5,991 comparable official LOG player-week totals**, with zero
disagreements larger than .01 points.

## Did LB scarcity hold up?

Actual points by the waiver options picked in advance, averaged across W11–14:

| IDP position | Top projected option | Third projected | Fifth projected |
|---|---:|---:|---:|
| DL | 3.75 | 3.75 | 3.94 |
| LB | 5.06 | 4.56 | 3.31 |
| DB | 7.88 | 5.19 | 9.19 |

The LB/DL ordering changes with the depth of the pickup. The small
realized sample and high variance do not support an LB-only scarcity
premium. The published projection pool itself is not a guarantee of
waiver eligibility at the following claim time, or of who can be started.

## Reproduce

From repository root, using Python 3.11+ and the archived files in this repo:

```sh
cd research/fv-waiver-replacement-v1
python fetch_inputs.py /tmp/log-fv-receipts
python backtest.py --inputs /tmp/log-fv-receipts --manifest historical-manifest.json --out /tmp/log-fv-replay.json
cmp results.json /tmp/log-fv-replay.json
```

Pinned history includes commit IDs, pre-kickoff timestamps and input hashes.
[Sleeper](https://docs.sleeper.com/) or [nflverse schedule data](https://github.com/nflverse/nfldata/blob/master/data/games.csv)
may be corrected later; a changed feed fails exact reproduction rather than
silently replacing evidence. For a separate amended replay, explicitly
accept refreshed public feeds to a new scratch directory and save a new
report. Exact historical projection and roster files are always pinned.

See [protocol](protocol.md) and [full results](results.json). A separate
incumbent freeze holds all 660 quoted rows as of the recorded time, with 652
uniquely ID-resolved for future comparisons. The live deployment is not
modified. This test diagnoses short-term production only; a later NFL season
and a pre-registered long-horizon challenger are needed before changing FV.
