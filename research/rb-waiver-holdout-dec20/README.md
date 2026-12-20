# LOG young-RB value versus actual waiver replacements

**Decision: don't change live Fair Value.** The young-RB workload blend was modestly better than frozen FV when forecasting next-week points above replacement. Recent LOG points per game did better than both on the four-week status-screened test. This does not demonstrate that any player has the wrong dynasty price.

## Reconstructed Week 7–14 replay

- Undid 591 completed ownership-changing transactions from current public LOG rosters, including active, reserve and taxi. Excluded failed transactions. Reconciled post-week membership in all eight historical matchup receipts independently, and independently matched 3,585 official LOG player-week score entries within 0.011 points.
- Six hours before each first kickoff, excluded owned players and recent drops (72-hour buffer vs. two-day waiver clearance). A waiver candidate needed two recent appearances with actual offensive snaps, and a recent NFL team with a game scheduled. Projected waiver options using prior LOG points with a two-game shrinkage prior, selected the top 3 **before** reading that week's performance, then used the median of at least 2 observed scores. Top-5 sensitivity requires 3 scores. Missing games are never zero-filled. This is a hypothetical choice from genuinely unrostered players, not proof a particular claim would have cleared.
- Start with the prior frozen main FV, age 18–25, and 3 completed weeks of snap data. Compare frozen FV percentile, the same 75% FV + 25% minimum 3-week snap-share percentile, and recent LOG points per game. Same known rostered young RBs and same outcome for all. Fit score scaling on Weeks 7–10 only. Declared later chronological evaluation on Weeks 11–14.
- Two sensitivity checks: use the most recent **completed** NFL week's roster status (ACT and same NFL team) to reject doubtful replacement options, never the outcome week's status; also calibrate player points and subtract the *forecast* replacement score rather than calibrating net points directly. The status screen is an exploratory sensitivity after coverage trouble, not an untouched second validation. nflverse status and snap files are retrospective dated-week data, not independently locked pregame files.

### Held-out mean absolute error (lower is better)

| Replacement screen and target | Weeks scored | RB player-weeks | Frozen FV | 75/25 blend | Recent LOG PPG |
|---|---|---:|---:|---:|---:|
| Top 3, ownership + prior usage | 13–14 | 21 | 5.53 | 5.40 | 5.64 |
| Top 5, ownership + prior usage | 11, 13–14 | 35 | 7.05 | 6.75 | **6.58** |
| Top 3, prior NFL active status required | 11–14 | 49 | 8.41 | 7.95 | **7.37** |
| Top 5, prior NFL active status required | 11–14 | 49 | 7.36 | 6.90 | **5.92** |
| Top 3 with as-of waiver forecast, prior NFL active status required | 11–14 | 49 | 7.18 | 6.65 | **6.42** |

For the status-screened top-3 result, blend minus FV is −0.46 LOG points (player-cluster paired 95% interval −0.94 to +0.02). The forecasts-alt result also did not beat recent PPG. None justifies repricing or treats a healthy-week role as always available. The incomplete unscreened weeks are a real source-coverage problem, not discarded unfavorable results.

### Wider checks from this work block

- **WR/TE:** 70% frozen FV rank + 30% prior receiving workload with shrinkage improved W11–14 next-game ordering from **65.48% to 67.78%** (125 players, 11,746 observed pairs). Recent LOG PPG was **70.13%** and beat it every week. Blend vs. PPG paired interval −5.09 to +0.13 percentage points; TE result materially worse than the PPG baseline. That is a no-promotion finding, not evidence that youth doesn't matter for dynasty.
- **External market:** Match 308 players at the same position on both [FantasyCalc](https://fantasycalc.com/trade-value-chart) and [StatChasers](https://statchasers.com/dynasty-command/help/dynasty-values-api); 44 diverge by ≥25 within-position percentile points in the same direction on both. Young players (≤25) have 26/166 corroborating low LOG ranks vs 2/142 older players. The two providers' position rank correlations are .91–.94; neither is independent truth. None of the 56 historical model captures has a dated external dynasty board. Live comparisons can't be used as past forecasts.

## Prospective research, no app or quote writes

The workflow can register this exact RB comparison in Week 16 and Week 17 only. It requires all prior games completed and mature, exact roster accountability, stable readback, genuine prior snap and roster coverage, current committed quote source, and at least 20 minutes to first kickoff. It fails closed rather than backdating. A pregame GitHub Actions run completes and saves a SHA-256 digested artifact; grading checks the receipt against the independently recorded run and revision and grades only verified completed games. A locally generated file without independent run evidence cannot be graded. A healthy run alone isn't evidence that the artifact exists. This study is still about next-week lineup points, and should not be promoted to dynasty pricing without a broader, predeclared later evaluation.

### Run locally

Use Python 3.12+ and Node 22+. `python -m unittest discover -s research/rb-waiver-holdout-dec20 -p 'test_*.py'` exercises timing, roster custody, withholding and receipt grading with synthetic data.
The historical replay accepts a directory with `repo/`, `owner/league.json`, `owner/rosters.json`, `owner/tx-{1..18}.json`, `owner/match-{7..14}.json`, `stats/{1..14}.json`, `snaps.csv`, `games.csv`, `roster_weekly_2026.csv.gz` and `ids.csv`. Those are public [Sleeper API](https://docs.sleeper.com/) reads for the LOG league, [nflverse scheduling and PFR data](https://github.com/nflverse/nflverse-data) and the [DynastyProcess ID map](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv). Run `python research/rb-waiver-holdout-dec20/replay.py /path/to/inputs` with optional `--prior-active`. The original archive revision was `1bf77eb74c4f734d7d44870ebf65ea8df7f09dfb`; live owner data requires matching complete transaction receipts to reproduce the historical ownership windows. Raw rosters and individualized outcomes are not committed here.
