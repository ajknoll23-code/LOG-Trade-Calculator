# Sustained young-player role shadow replay

**Decision: no FV change.** Simple persistent snap workload modestly improved overall next-game ordering in this historical replay. The uncertainty spans no benefit, W14 worsened, and the TE result does not support a broad developmental-TE boost. This is not a market-price or multi-year production validation.

| Split | Unique players | Player-weeks | Pairs | Frozen FV | Role blend | Paired 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| W7–10 development | 87 | 211 | 2,068 | 70.94% | 71.76% | −0.97 to +2.73 pp |
| W11–14 holdout | 67 | 194 | 1,650 | 64.24% | 66.18% | −0.50 to +4.45 pp |

The 1.94 percentage-point holdout point estimate does not justify a live repricing. The test improved W11–13 but slipped in W14 (65.79% to 64.87%). The largest encouraging split was RB (72.98% to 77.64%, 20 players and 53 player-weeks); it is exploratory with just four held-out weeks and several position splits. TE went from 60.22% to 59.68% (nine players and 29 player-weeks). QB coverage is too sparse to draw a conclusion.

## Method

1. Use ages 18–25 offense from available archived LOG quotes, not the 77 named market gaps. Use the latest eligible frozen quote before the target week's first kickoff. Hold W11–14 apart from the earlier development segment. A prior week's snaps are eligible only after its final scheduled kickoff plus six hours; require three verified earlier observations with unambiguous exact Sleeper-to-PFR identity and exclude ambiguous duplicate source player-week rows.
2. Fixed challenger: 75% frozen within-position FV percentile plus 25% percentile of the minimum observed snap share across those three completed prior weeks. Calculate both percentiles first on the pregame cohort, **including players who later miss the target game**. Only then score same-week player pairs whose two actual points results are observed. There is no zero-fill for missing or non-playing weeks. This is a retrospective evaluation of historical data; provider snap rows themselves were not independently timestamp-frozen for this test.
3. Label is which member of a same-position pair scored more next week under actual LOG scoring. Exclude tied actual points; split tied predictions half credit. Require at least five observed players in a position-week. Report player-cluster paired bootstrap intervals (1,250 seeded samples). These intervals do not capture uncertainty across new NFL weeks or season-to-season shifts. The original diagnostic normalized on the realized cohort; the audited result corrects it to pregame eligibility without tuning weights.

Next test: prospectively freeze the same challenger in eligible young RBs and compare future LOG points above an actual, pregame available replacement. Keep near-term role evidence separate from dynasty price promotion and collect multiple later windows.

## Reproduce

From a directory containing the original public checkout at `repo/`, plus the public input CSVs, run `python repo/research/young-offense-role-shadow-dec20/evaluate.py /path/to/directory`. The committed outcomes and frozen quote history are in `repo/research/model-history/` (original checkout 948a692f5808372c067d7755fb1d6b8b61618bb7). External inputs:
- `ids.csv`: [DynastyProcess exact ID crosswalk](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv)
- `snaps.csv`: [nflverse PFR snap counts](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts)
- `games.csv`: [nflverse game schedule](https://github.com/nflverse/nfldata/blob/master/data/games.csv)

No market data, subscriber inputs, or quotes were altered. See `results.json` for exact week scopes, captured quote times, position splits, and cohort sizes.
