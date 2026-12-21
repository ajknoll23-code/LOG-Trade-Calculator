# Week 14 LOG reprice proposal

**Review only. 77 of 661 quotes move in the full shadow; none have changed live.** [Every player and the reason to move or hold](W14_REPRICE_BOARD_DEC21.csv). The completed Week 14 stats are frozen; the incumbent quote baseline is the publicly deployed fixes at `621384bc79e47c7fae27e2c8269ca8b3b54c2541`. No partial Week 15 results enter the pricing exercise. The source bundle has 629 verified inputs (594 model rows and 35 actual-only rows), not 629 validated price moves.

| Position | Reviewed | Proposed increases | Proposed decreases |
| --- | ---: | ---: | ---: |
| QB | 72 | 0 | 0 |
| RB | 109 | 7 | 4 |
| WR | 131 | 16 | 12 |
| TE | 48 | 5 | 2 |
| DL | 101 | 11 | 7 |
| LB | 87 | 2 | 0 |
| DB | 87 | 9 | 2 |
| K | 26 | 0 | 0 |

## Start with Jeremiah Trotter Jr.

**852 → 1,714 FV for review, with a working 1,394–1,747 range.** That's roughly **an early 2027 fifth to a late/mid fourth** on today's generic LOG board (early fifth 1,394; late fourth 1,731; mid fourth 1,740). This is an anchor to currently quoted assets, not a trade observed at that price. The numerical range is not a statistical confidence interval.

- The nine verified games with defensive snaps averaged **13.89 LOG points**, with **15.83 recent PPG and 77.7% recent defensive snaps**. Lower 2025 usage and production are explicitly in the forecasts. His current 852 is a missing-production fallback, not a measured grade. At the heavier screen, 98.27% of stratified resamples point up against the fallback; that supports direction, not 1,714. The earlier 979 was capped by design, and 1,150 is the wider raw-input stress variant, not the peer-based answer.
- **Trenton Simpson (1,714)** is a useful comp: 15.56 recent LOG PPG, 80.8% recent snaps, and similar season usage. Simpson has 13 qualifying games and a better conservative two-stage forecast; don't pay a premium over him yet. **Micah McFadden (1,747)** has nearly 100% recent snaps in this window with lower recent points. **Jihaad Campbell (2,640)** has 93% recent snaps, a longer verified role, and both stronger two-year LOG forecasts. These are all incumbent LOG quotes, not independent market corroboration.
- Philadelphia [confirmed the in-season rotation with Campbell](https://www.philadelphiaeagles.com/news/eagles-at-commanders-inactives-nfl-2026-week-8-sunday-night-football), noted [Baun's move to IR](https://www.philadelphiaeagles.com/news/steelers-vs-eagles-game-recap-2026-nfl-week-11-salute-to-service-saquon-barkley-devonta-smith-aaron-rodgers-tj-watt), and [ruled Trotter out of Week 14 after his concussion](https://www.philadelphiaeagles.com/news/colts-vs-eagles-injury-report-2026-nfl-week-14-jeremiah-trotter-jr-riq-woolen-dallas-goedert). A genuine production upgrade doesn't prove next season's workload. [He was active again in Week 15](https://www.philadelphiaeagles.com/news/seahawks-vs-eagles-inactives-injuries-week-15-2026-jeremiah-trotter-jr-dallas-goedert-drew-kendall-jonathan-jones); that is context only, not used in the Week 14 price.

## Three distinct layers

1. **Six exact missing-input defenders:** beyond Trotter, Banks 718→803, Will Lee III 718→825, Byron Murphy Jr. (DB) 641→737, Davison Igbinosun 556→639, Kendal Daniels 924→1,062. The smaller changes are the strict [role/points sensitivity pilot](ALL_POSITION_VALUE_REVIEW_DEC21.md), not a blanket IDP bump.
2. **Four individually reviewed WRs:** Jefferson 3,663→4,239; Pittman 3,427→2,228; Shaheed 3,106→2,082; Pat Bryant 1,900→2,565. See the separate [WR sensitivity and market alignment](WR_FOCUSED_REFRESH_DEC21.md). Jefferson vs. Nico isn't forcibly reversed; Nico stays 5,490 in this board. Being less wrong is not proof of absolute calibration.
3. **67 broader experimental moves:** hold owner pins, unsafe identities, availability concerns, thin histories, unproven NFL-vs-LOG role bridges, known recently refreshed inputs and fallback-only rows. Require both forecasts to move the same direction vs. the prior-year-only forecast. Discount year two at 0.65. Take the nearer ratio, shrink by taking its square root, and limit to ±12%. Omit changes below 100 FV or 5% initially. Scale the larger side down within each position rather than giving the whole player pool a raise against fixed pick prices. The broad arm nets to zero by position; the individual cases net +389. Before this constraint the whole proposal would add 19,952 FV. Do not force a broad QB shift without stronger current role evidence, a broad LB shift after its newest top-tier holdout regressed, or a kicking reprice based on actual-only data. Top 12 incumbent DBs are held for the same holdout reason.

All [historical tests](ALL_POSITION_VALUE_REVIEW_DEC21.md) evaluate football outcomes, not manager willingness to trade. The older time-ordered studies support refreshing inputs; the most recent completed group tests are mixed at the top. The budgeted 77-row mapping is a new review policy, not a separately proven production policy. The alternative sensitivity column for each floor case and the unbalanced column across all players are different tests; none is a user-visible quote.

## Tests and release decision

- Native formula inversion reproduced **all 77 exact proposed prices** through all three roster-load orders. The exact static board moved 69 quotes, with **zero initial-to-loaded differences for those repriced static quotes**, and no changed owner pins. Quote identities, positions, birthdays, and unselected quotes were unchanged. The experiment wrote temporary HTML only.
- On the actual package engine, 2,632 of 36,000 synthetic player-trade labels changed, with 725 package on/off switches. Unbudgeted: 4,846 labels and 1,286 switches. Just the ten player cases: 595 and 163. Separate 18,000 near/far boundary scenarios included 54 unchanged hypothetical pick values; the two mixed player/pick cohorts changed 134/6,000 away from boundaries and 681/6,000 near them, with zero player-only package premium on pick trades. An intentionally selected near-boundary player-only stress case still moved the premium by over 5,600 FV. These are selected stress samples, not forecasts of actual trade frequencies.
- **Do not ship the broad reprice as-is.** Rerun with complete Week 15 input coverage and recheck the ten best-supported individual cases first, starting with Trotter. Verify both sides refresh together for saved trades ([atomic refresh draft #103](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/103)) and review package jumps before any numeric release. Keep draft picks, formulas and live quotes unchanged while reviewing. There is not enough strictly prepriced LOG trade evidence to validate either 77 point prices or an abrupt board reset.

Run `bash run_w14_reprice.sh /path/to/pinned/main /path/to/new/output-dir`. The runner emits the quote receipt, full board, and both package samples without changing the checked-out website.
