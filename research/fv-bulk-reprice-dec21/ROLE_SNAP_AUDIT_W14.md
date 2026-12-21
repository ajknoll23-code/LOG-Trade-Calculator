# LOG: role labels, measured workload and price, player by player

**Review-only audit of all 661 canonical quotes.** [Full player spreadsheet](ROLE_SNAP_CENSUS_W14.csv) · [Method, coverage and snap replay totals](ROLE_SNAP_RECEIPTS_W14.json). No player prices, displayed labels, projections, picks or production files changed.

**Main decision:** Replace words that look like a talent rating with actual usage. Keep **playing time**, **scoring per opportunity** and **role stability** separate. Do not replace a seven-label price ladder with a seven-bracket snap ladder.

## What is priced today

- The app's curated role is a stored label, not a snap calculation. Roster sync preserves curated labels; runtime rows get a narrow depth-chart label for QB1/QB2, otherwise Speculative. The no-data runtime floor already stops those runtime labels from inventing production.
- The price uses position weight × production multiplier × age multiplier on the 5,500 scale, unless there is an explicit owner pin. Verified production usually overrides the role ladder. For sparse legacy entries the stored label can supply the production multiplier (Elite 1.40, Every-Down 1.15, Starter 1.00, Rotational .65, Understudy .57, Depth .35, Speculative .22). No observed snap percentage is read in those branches.
- Elite independently floors sub-.65 production at .65 in applicable cases and can add a separate young-RB age premium. Exact label edits on all seven test tags show 401 players *could* move, but only **80 current quotes** moved in the strict removal comparison: **77 legacy fallbacks, two Elite RB age premiums and one Elite production floor**. **57** runtime-floor quotes already ignore the labels. Explicit price pins stayed fixed.
- A full deletion that dumps unsupported rows to a generic floor cut all 80 affected quotes. Removing only the overrides where there is measured production above the floor still produces three nontrivial changes: Jeanty 7,035→5,305, Bijan 7,810→7,541, Kool-Aid McKinstry 3,110→2,845. These are diagnostic removals, not recommended prices.

## What the verified snaps actually say

The join reconciled [nflverse's PFR snap counts](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts) to both teams on all 208 completed 2026 games through Week 14. We reconciled a separate 272-game 2025 season for comparison. Unit percentages are the mean of provider-reported game percentages, not total snaps divided by a guessed denominator. The spreadsheet shows both **observed rows including explicit zeroes** and **active-unit games**. No record is not zero. Kickers use special-teams snaps only; they are not compared with offensive or defensive volume. Recent in the snap columns means the last three observed or active games as labeled; recent LOG PPG uses the frozen four-game/five-week window. Scoring efficiency is displayed only when snap and scoring samples match, and is raw LOG scoring, not adjusted for big-play noise.

| LOG position | Quotes | 2026 game record | Positive snaps on relevant unit | Current prices depend on role | Usage/label conflicts flagged |
| --- | ---: | ---: | ---: | ---: | ---: |
| QB | 72 | 62 | 61 | 13 | 6 |
| RB | 109 | 98 | 98 | 15 | 3 |
| WR | 131 | 124 | 124 | 15 | 7 |
| TE | 48 | 46 | 45 | 7 | 2 |
| DL | 101 | 93 | 93 | 3 | 0 |
| LB | 87 | 84 | 84 | 9 | 17 |
| DB | 87 | 86 | 85 | 2 | 33 |
| K | 26 | 24 | 24 | 16 | n/a |
| **All** | **661** | **617** | **614** | **80** | **68** |

44 have no observed 2026 game row in scope: 30 exact NFL identities without a matched game record, six conflicting/missing NFL links, eight unresolved calculator quote identities. Three more have a verified game row but no snaps on their LOG unit. Never infer zero ability or an injury from these gaps. 72 players with positive relevant-unit snaps still have no production multiplier, including 24 kickers. That's an input problem, not a reason to promote a label.

The 68 conflicts are review flags, not 68 bad prices. They compare descriptive evidence (including >=80% in at least four of the most recent six observed games, a recent three-game mean >=80%, and a recency guard) against the old label. Only **two** overlap the currently label-priced group: blindly changing Tommy DeVito or Malachi Fields from Speculative to Every-Down would move them from 1,573→8,223 and 1,004→5,966 respectively, without a new production input. Those are counterfactuals, not acceptable prices.

### Three different jobs, three different answers

- **Alex Anzalone (LB): full-time usage, not elite production.** He averaged 99.0% of defensive snaps across 13 active games, 98.7% in the most recent three observed games. His 9.87 LOG PPG and 16.59 LOG points per 100 defensive snaps ranked 63rd of 74 comparable LBs by the latter measure (eight active games minimum). Current tag: Rotational. Every-Down would still be 2,407 FV; Elite alone would jump to 2,556. Display the evidence and leave the value alone in a display-only fix.
- **Jeremiah Trotter Jr. (LB): less playing time, more scoring when on the field.** 66.33% active-game snaps, 77.67% most recent three; nine games with defensive snaps. 13.89 LOG PPG and 29.00 points/100 defensive snaps in this sample. The current 852 FV is a runtime missing-data floor; changing his label cannot fix it. Recent efficiency is not a full-time guarantee and should be shrunk before forecasting.
- **Bryce Young (QB): reliable role, stale production input.** 97% across 13 active games, 100% most recent three and 19.39 LOG PPG. Every-Down correctly describes observed usage; changing it to Elite moves 3,946→4,344 through the pricing floor, not through refreshed production. The proposed ~4,350 benchmark must stand on actual QB production and role security, not the string.

## Recommended next change

1. **Display-only first:** show the unit, snap percentage, game count, recent period and points on distinct lines. Example: “Full-time usage · 99% defensive snaps · 13 games” and “9.9 LOG PPG.” Keep exact availability checks and a clear unavailable-data state. Do not call someone elite because of high participation or treat rotation as low talent. For K, show kicking opportunity/production separately.
2. **Forecast workload before pricing it:** A chronological next-observed-game replay compared last game, last three and season-to-date. Last game was most accurate on both seasons for QB and LB; three games was better for WR and TE; DB/RB/DL were mixed on the best averaging window. Even the best LB estimates missed by ~10 percentage points. The replay is conditional on an observed next game for the same team and today's matchable cohort, not an injury or trade-value model. Do not use one ruleset for all positions. Test eligibility, absence and role durability separately.
3. **Retire each pricing path with evidence:** use timestamped expected participation × expected production conditional on playing, without counting the same volume twice. Missing-data priors need separate rookie/backup/K validation and uncertainty. Handle the Elite RB age bonus as a separate empirical test. Don't lift limitations on publishing values until the replacement beats the baseline on point-in-time holdouts, exact player IDs/owner pins/picks stay fixed, and whole-board replays agree across loading and saved-quote refresh.

Reproduce with `bash run_role_snap_census.sh <pinned-main> <public-input-directory> <new-output-dir>`. Input filenames: `snaps.csv` (2026 PFR), `snaps25.csv` (2025 PFR), `games.csv` from [nflverse](https://github.com/nflverse/nfldata/blob/master/data/games.csv), and `identity.csv` from [DynastyProcess](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv). The reviewed exact-ID overlays fail closed on conflicts. Audit scope is the public 661-quote board, not every name in Sleeper. 
