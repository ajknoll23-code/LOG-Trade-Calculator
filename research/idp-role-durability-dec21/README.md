# Measured IDP workload is useful. The trade-price conversion is not ready.

Research only. Uses the public calculator at `621384bc79e47c7fae27e2c8269ca8b3b54c2541`, Week 14 of 2026, not a partial Week 15. This draft changes no production input, price, owner pin, pick, workflow, or deployment.

## Decision

- Keep **Alex Anzalone at 2,407 FV**. His “Rotational” label is a display error: 99% of defensive snaps across 13 active games, 9.87 LOG points per game, 63rd of 74 eligible LBs in points per 100 defensive snaps. Full-time usage is factual; an Elite price bump is not.
- **Jeremiah Trotter Jr. at 1,714 FV is a legitimate trial quote, not a robust default.** He can produce at that opportunity level, but when both starters have played he has had far less opportunity. Keep his live quote unchanged and show low/expanded playing-time scenarios in a draft, instead of treating 979 as a ceiling or 1,714 as a statistically established fair price. Trenton Simpson (1,714) is a useful conversation anchor; it is not an executed Trotter trade.
- Don't expand a price pilot to the other defenders just because they clear a football-input check. The candidate screen covered **35** cases, including Anzalone as a measured-production control. **18** had enough evidence for a football scenario, not a price; **16** were held for unresolved identity/on-field role, sample/workload, or availability. The existing six more conservative missing-input flags remain separate from this draft.

## Trotter: the opportunity changed more than his rate

| Week 14 role context | Games | Defensive share | LOG PPG | LOG pts/100 defensive snaps |
| --- | ---: | ---: | ---: | ---: |
| Zack Baun and Jihaad Campbell both played | 6 | 13.0% | 2.58 | 26.72 |
| At least one did not play; exclude Trotter's W13 concussion game | 5 | 97.2% | 21.15 | 30.21 |

Recorded game splits are conditional case evidence, not an availability model or randomized groups. Includes explicit zero defensive snaps when PFR recorded him in a participating game; does not interpret missing rows as an injury diagnosis. The Eagles described rotation behind Campbell/Baun, with starting opportunities when [Baun missed Week 4](https://www.philadelphiaeagles.com/news/rams-vs-eagles-injury-report-2026-nfl-week-4-devonta-smith-puka-nacua), [Campbell missed Week 8](https://www.philadelphiaeagles.com/news/eagles-at-commanders-inactives-nfl-2026-week-8-sunday-night-football), and [Baun went on IR before Week 11](https://www.philadelphiaeagles.com/news/steelers-vs-eagles-injury-report-2026-week-11-salute-to-service). Trotter's [Week 13 concussion and Week 14 absence](https://www.philadelphiaeagles.com/news/colts-vs-eagles-injury-report-2026-nfl-week-14-jeremiah-trotter-jr-riq-woolen-dallas-goedert) are not evidence that he lost a job. [Baun signed through 2027](https://www.philadelphiaeagles.com/news/zack-baun-eagles-agree-to-terms-free-agency) and [Campbell signed a four-year rookie deal in 2025](https://www.philadelphiaeagles.com/news/eagles-sign-jihaad-campbell). Neither contract proves future depth, but one must not assume a starting vacancy.

**Week 15 follow-up, out of model:** With Baun still out, Trotter cleared protocol and played 60/60 defensive snaps against Seattle, with 11 solo and five assisted tackles worth 22.25 LOG points. Campbell played 54/60. [Team injury report](https://www.philadelphiaeagles.com/news/seahawks-vs-eagles-injury-report-2026-week-15); [Official gamebook](https://www.nflgsis.com/2026/REG/15/60387/Gamebook.pdf#page=1), PFR and exact Sleeper game records support the snap and scoring receipts. This verifies the high-opportunity path while a teammate is out, not its persistence when both incumbents play.

A deliberately unweighted scenario grid gives ~37, ~98, ~159, ~220 and ~280 season-equivalent LOG points when 0%, 25%, 50%, 75% or 100% of opportunities resemble the higher-workload regime. It uses the observed role split and regularizes per-snap rate; these are conditional outcomes under assumed workload, not predictions of those probabilities. No probability over those five cases is assigned.

## Forward-held-out test

At each W14 origin, learn next-season snaps per team game from measured current/past workload and age, fit only on seasons whose complete outcomes were known before that origin, then multiply by separate tackle and big-play rates with position priors (250/650 pseudo-snaps). No current quote, next game's result, depth label or Elite tag enters these football features. Use exact player/game/team matching; single-team feature scope, observed actual next season; exclude unresolved receipts and multi-team feature cases. Model in the verified football role, retain an explicitly audited LOG eligibility bridge for present-day scenario comparisons. No position-label conversion is assumed for an unverified bridge.

2,301 player-season predictions, 2022 W14 → 2023 through 2024 W14 → 2025. Compare to current LOG points scaled per team game, a snaps-only rank and a synthetic age-shaped floor. This is a fitted workload forecast comparison, not a reprice backtest. MAE is mean absolute next-season LOG points error.

| Latest fully observed outcome (2025) | n | Current points run rate MAE | Component model MAE | Pair-order accuracy, run rate → model |
|---|---:|---:|---:|---:|
| DL | 269 | 36.35 | 33.59 | .723 → .718 |
| LB | 208 | 53.31 | 47.44 | .735 → .746 |
| DB | 295 | 45.49 | 39.22 | .717 → .721 |

Absolute error improved in 8 of 9 position-year comparisons. For the **smaller newer-role LB subgroup**, MAE worsened in the first holdout, improved in the other two, and ranks worsened slightly in the middle. Latest: 61.27→45.61 MAE; pair ordering .650→.664, n=27; paired bootstrap error delta interval −31.17 to −0.67 LOG points. This argues for research use, not a flat new-role boost. Model evaluation uses all outcomes including low/no next-year production in the exact coverage sample; it does not assume every player retains a job. Bootstrap interval is per cohort and does not account for cross-season drift.

### Young-LB role durability

In the 2022–24 W14 origins, compare age 22–27 linebackers with at least eight current defensive games and at least 45% recent defensive snaps. Separate low prior usage (≤19.5 snaps per scheduled game) from established prior usage (≥35.75), and pool only the first eligible origin per player in each group. Attrition is substantial: **19/45 (42%, Wilson 29–57%)** of the newly used group reached 650 snaps in 10 or more games the following season, versus **30/45 (67%)** of the established-use group. Latest complete origin: 5/19 versus 12/17. With a lower 550-snap/9-game bar the pooled new/established results were 51%/78%; at 725/11 they were 40%/58%. The middle range of following-year snaps in the newer-role group was 307–848. These are cohort outcomes, not a personalized probability for Trotter, an injury diagnosis, or an estimate of what a manager will pay.

## No validated price translation

The same-position, age-near seven-neighbor median is explicitly a failed diagnostic: it assigns 2,415 to Trotter's all-incumbents-available case, even though that 37-point scenario lies below the support of the quote comparables. It also gets nonmonotone at the upper edge. The alternative monotone mapping refuses unsupported ranges. Even where supported, leave-one-player-out errors against incumbent prices are **714 DL, 751 LB, 475 DB FV** on 64/54/54 players respectively; exactly half of LB tests fall within 20% of the held incumbent quote. The incumbents themselves are not verified market exchange rates. Do not use either mapping as a replacement formula. Output peer quotes/diagnostics are intentionally not release prices.

The calculator's real quote entry calculation can produce exactly **1,714 FV** for Trotter at raw input ~0.29917319. In native replay that changes exactly one loaded quote under all three roster load orders, zero static quotes, and leaves Anzalone and the 2027 pick ladder untouched. Mid fifth is 1,282, early fifth 1,394, late fourth 1,731. 1,714 is just below the late fourth quote. This is math, not proof of accepted trade value. On 36,000 constructed trades, Trotter-only 1,714 changes 80 verdicts and toggles 31 packages (131 cases involved Trotter); 1,282 changes 70 verdicts and toggles 17 packages. None of these are offer frequencies. Keep natural draft-price boundaries separate from risk/availability interpretation.

## Reproduce

- Place the pinned main checkout at `ROOT/main`, this research checkout at `ROOT/review`, and public source files at `ROOT/sources` (`games.csv`, `identity.csv`, `snaps.csv`, `snaps25.csv`, as in `ROLE_SNAP_AUDIT_W14.md` in the base research branch).
- Run `node ROOT/review/research/fv-bulk-reprice-dec21/role_label_shadow.cjs ROOT/main ROOT/board.json --full-board` and `node ROOT/review/research/fv-bulk-reprice-dec21/full_quote_capture.cjs ROOT/main ROOT/quotes.json --replay-at 2026-12-21T06:29:00Z`.
- Run `python idp_component_replay.py ROOT ARCHIVE > receipt.json`. Network acquisition is supported if public files are missing. For cached reproducibility, `ARCHIVE` contains `snap-YYYY.csv` for 2019–26 and gzip-compressed official Sleeper regular player stats at `raw/YYYY-W.json.gz` for all games 2019–2025 and W1–14 only for 2026. All joins verify contemporaneous games, teams and IDs against completed schedules.
- Run `node idp_native_quote_probe.cjs ROOT/main`. This evaluates the existing application functions in memory; no calculator files are written. The separate synthetic package stress uses `wr_live_package_stress.cjs` with exact quote fixtures and Trotter-only trial columns. This is not full browser/deployment verification.

Next evidence: complete Week 15, a distinct comparison with both incumbents genuinely available or reliable role-changing news, prospective matched forecasts, and comparably priced LOG deals. Short-term points help identify which players to review; they are not a dynasty market calibration.
