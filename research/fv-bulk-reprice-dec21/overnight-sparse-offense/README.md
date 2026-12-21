# Thin-history offense: replace tags with verified workload and production

**Research only. Do not change live FV.** This is the offense track of the overnight role and reprice review: the [full-board census](../ROLE_SNAP_AUDIT_W14.md) identifies prices that depend on labels. This test asks what evidence should eventually replace those inputs for RB, WR and TE. QB, IDP and kicker cases have separate methods.

## Historical test

- Exact player and both-team fixture joins use the actual Sleeper raw scoring categories and PFR snaps. Covered 2018–2025 and the complete 2026 calendar through Week 14. Confirmed both clubs for all 208 games in scope for 2026. Preserved the historical cancelled BUF–CIN fixture exclusion; rows with conflicting scoring/participation IDs/fixtures are not silently repaired.
- A player is in the comparable thin-history cohort only if the position was observed by that checkpoint, he had at most six prior-season games with positive snaps, and he had four current-year observed rows plus some offensive snaps. No favorite player selected the coefficients. Training origins 2019–21, 2022 for regularization, completed future seasons 2023→24 and 2024→25 held out. The 2025→partial 2026 window is separate follow-up, not a third full season. Multiple evaluation weeks per player are clustered by identity in the intervals.
- Separate draft/age/prior evidence; measured snap and opportunities; and actual scoring per opportunity after 200-snap shrinkage. The target is next-year LOG points per scheduled game including unavailable games, tested again restricted to observed outcomes. This is a forecast of production, not an independent estimate of what another LOG manager will pay.

| Position | 2023 origin → 2024 (prior / current points / combined) | 2024 origin → 2025 | Readout |
| --- | ---: | ---: | --- |
| RB | 2.94 / 2.85 / **2.62** | 2.21 / 1.91 / **1.69** | Promising; uncertainty includes zero vs current PPG in both windows, so no universal promotion. |
| WR | 2.56 / **2.14** / 2.22 | 1.71 / **1.65** / 1.72 | Combined lost to simple current points in both complete windows. Do not bulk apply. |
| TE | 1.24 / 1.67 / 1.17 | 1.45 / 1.12 / 1.19 | Snap/opportunity model alone was 1.16 and 1.03, better than using current PPG both times; sample is still too small to map to a point price. |

Numbers are mean absolute forecast error in LOG points per scheduled game; lower is better. Full metrics, player-cluster sensitivity and data coverage are in [the holdout receipt](OFFENSE_HOLDOUT_DEC21.json).

## Check against archived LOG price order

Three disjoint real 2026 quote snapshots, captured after the prior week settled and before the next kickoff, scored against the next three completed weeks. No historical quote was regenerated. The half-forecast ordering preserved each matched position sample's exact price distribution. It improved RB ordered-pair accuracy in the three small windows (53.4→63.6%, 51.6→59.5%, 57.5→65.8%; n 10,12,12) but failed early at WR (77.8→75.6%, then 52.8→57.2%, 54.6→65.4%). No TE cell had four exact matches. Outcomes were points, not observed offers or exchange prices. See [the archived price-order replay](OFFENSE_ARCHIVED_QUOTES_DEC21.json).

## Five cases in the role-dependent bucket

| Player | Live FV | Verified pre-W15 evidence | Draft decision |
| --- | ---: | --- | --- |
| Emmett Johnson | 1,077 | 12.02 PPG in 13, 8.07 without his two best games; only 3.4 PPG and 2.5 carries-plus-targets per game in the last two. [Chiefs logs](https://www.chiefs.com/team/players-roster/emmett-johnson/logs/) confirm one carry in each of Weeks 13 and 14. | **1,428 peer scenario, not a release recommendation.** Two measured/price-eligible peers on the prespecified similarity screen: Braelon Allen 1,277 and Jonah Coleman 1,578. Their midpoint is a same-scale review case, not observed market clearance. Hold until the latest role evidence earns the move. |
| Malachi Fields | 1,004 | 80.08% season offensive snaps, 84.33% in his most recent three; 6.84 LOG PPG in 13, 4.52 after dropping two highs; only 1.7 in the latest two. | Upgrade the usage description, not to Elite. No blanket high-snap raise. |
| Ted Hurst | 864 | 56.77% season offensive snaps, 71.67% in the most recent three; 6.63 in 13, 13.6 in the latest two but 3.96 after dropping two highs. | Positive recent involvement, unproven durable level. Separate review, no manufactured quote. |
| Eli Raridon | 710 | 57.25% season offensive snaps; 5.43 in 12 and 3.89 without his two best games. | Review before lower-scoring peers; no sufficiently independent price tier. |
| Sam Roush | 756 | 87.33% snaps in his latest three, but 1.61 PPG over 13, 1.65 in the latest two. | Show the usage evidence, leave price alone. |

All RB/WR/TE label-driven rows, exact outcome gaps and case calculations are in [case evidence](OFFENSE_CASES_DEC21.json); none silently uses a name guess. Week 15 results do not enter the case prices. Public same-format FantasyCalc lists Johnson RB30 vs Braelon Allen RB35 and Jonah Coleman RB11; it is a second view of their order, not a source of LOG currency or a 1,428 guarantee. [FantasyCalc](https://fantasycalc.com/trade-value-chart)

The exact native calculator math can produce 1,428 by replacing only Emmett's raw missing production input: **one** static/loaded change across all three hydration orders, no opening-to-loaded difference, no other player changes or owner-pin movement. That value did not run live. In a 36,000-trade synthetic sample, 154 contained Emmett, 60 changed verdict labels and 18 switched whether package adjustment applied. These are stress tests, not real offer frequencies.

## Reproduce

From this directory, `python fetch_inputs.py /tmp/log-offense-source`; use Python with NumPy, SciPy and scikit-learn. Then `python sparse_offense_replay.py /tmp/log-offense-source .. /tmp/log-offense-out`, followed by `python archive_price_checks.py /tmp/log-offense-source /path/to/repo /tmp/log-offense-out/offense_holdout.json /tmp/log-offense-out/archive_price_checks.json` and `python dated_case_lens.py /path/to/repo /tmp/log-offense-source /tmp/log-offense-out/current_low_history_football.json /tmp/log-offense-out/offense_case_lens.json`. The case results do not write application files. The [existing native replay](../w14_reprice_replay.cjs) and package stress scripts ran on the exact 661-row W14 replay, changing only Emmett's proposed value in a temporary directory.
