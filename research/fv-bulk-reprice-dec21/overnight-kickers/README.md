# Kicker estimates should use kicking opportunity, not special-teams snap labels

**Research only.** This closes one overlooked part of the 80 role-driven prices. Many skilled kickers receive the same 963 FV simply because their legacy tag is Starter, and Andy Borregales receives 337 under the Depth tag. In the completed Week 14 evidence Borregales had kick attempts in every one of his 13 appearances and scored 7.15 LOG PPG; his observed special-teams share was 33.8%, a poor description of his hold on the kicking job. This does not prove he should match Brandon Aubrey, Cam Little or Ka'imi Fairbairn.

The exact PFR/Sleeper cohort of kickers with five verified games with attempts by W14 tested five completed next-season windows (168 player seasons total). Use prior-year league shot/make rates and a 25-attempt shrinkage prior with verified FGA/XPA opportunity. Keep next season availability separate from raw per-snap playing time. Do not double count overlapping 50+ and 60+ kick bands: official scored categories were read directly using LOG weights.

- Attempt opportunity had lower absolute error than current LOG points in **four of five** tests, but **lost the newest complete year** (3.07 vs 2.88 points per scheduled game) and lost uniform pricing-style forecast in another year. It does not validate a K FV curve.
- Special-teams percentage alone had near-zero or negative rank correlation in three windows, and was worse than the prior-season uniform forecast by MAE in all five. Use it only as participation evidence, not a price or kicking-talent signal.
- 21 current exact kicker cases had sufficient verified attempts for comparison. Preserve all current kicker FV and keep kickers out of player-only consolidation package estimates. A weekly kicking opportunity diagnostic may have merit; don't replace a narrow dynasty price ladder with a snap-share ladder.

[Receipt](KICKER_OPPORTUNITY_DEC21.json). From this directory run `python kicker_opportunity.py /path/to/overnight-public-sources /path/to/repo output.json`. The inputs and source freeze are shared with the sibling [offense audit](../overnight-sparse-offense/README.md).
