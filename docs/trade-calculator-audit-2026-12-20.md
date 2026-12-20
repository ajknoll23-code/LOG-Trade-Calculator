# Trade Calculator audit · December 20, 2026

**15 player quotes needed factual or mechanical corrections. Nobody was manually repriced to match another calculator.** The two price fixes were scoped and tested separately. Values below use the same December 20 UTC replay date for the old and new boards.

## The quote corrections

[Runtime production floor repair (#75)](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/75): a roster-only player could receive an established-player role estimate even when their recorded input was just the 0.15 floor. Mason Rudolph incorrectly became the calculator's highest-priced QB. The fix now keeps the floor on roster-only profiles in that exact condition and uses the original model in every other case.

| Player | Before FV | Corrected FV |
|---|---:|---:|
| Mason Rudolph | 7,150 | 1,073 |
| Jawhar Jordan | 885 | 604 |
| Will Shipley | 1,077 | 734 |
| Jaylen Wright | 1,077 | 734 |
| Raheim Sanders | 1,077 | 734 |
| James Conner | 668 | 455 |

[Verified age inputs (#78)](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/78): 23 birthdays had already passed but the curated whole-year values had not rolled forward. Their exact identities and birth dates were checked against official Sleeper data and the public DynastyProcess crosswalk, with selected NFL/club bios as a further check. Nine quotes move under the **existing** age curve; the other fourteen price points remain identical. See the [exact receipt and source notes](../model/releases/dec20-verified-whole-year-age-inputs/README.md).

| Player | Before FV | Corrected FV |
|---|---:|---:|
| Kevin Coleman Jr. | 1,426 | 1,676 |
| Barion Brown | 1,426 | 1,676 |
| Dee Alford | 2,819 | 2,588 |
| Nahshon Wright | 2,741 | 2,533 |
| C.J. Gardner-Johnson | 2,435 | 2,235 |
| Kaleb Elarms-Orr | 968 | 1,162 |
| Shemar Stewart | 1,007 | 1,199 |
| Haason Reddick | 1,969 | 1,793 |
| Malik Benson | 1,037 | 1,210 |

Of 660 matched hydrated quotes, **645 kept the exact same value** across the combined price repairs. No curve, position weight, owner anchor, pick scale or package multiplier was replaced. Market and vote-based snapshots keep their own date; any old row with a stale FV center is withheld.

## Other bugs fixed

- **Lineup Impact:** restored the working official Sleeper weekly projection route, verified complete roster sections, required actual position-specific projection inputs (a missing projection is not zero), excluded inactive players, and fixed the desktop verdict panel intercepting clicks. The real Week 16 feed supplied 1,168 usable rows and all 12 teams could fill 17 lineup slots. This remains a partial scoring scenario, not a lineup submission.
- **Verdict:** numbers just below the 7% or 20% cutoff no longer round into the next band. Fractional package shortfalls do not display as exact ties. This changes the label, not the arithmetic.
- **Trade Comps:** a report that claims a deal is graded despite an unresolved asset no longer awards a false win/loss. All 95 valid existing grade receipts still pass; 380 contradictory synthetic mutations were refused.
- **Saved quotes and evidence ([#76](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/76)):** explicitly refresh a saved quote only when its exact player ID still matches. Other quotes, What-if entries and picks stay untouched. Optional Market or vote evidence cannot substitute a conflicting ID, and a pick is not counted as an unrated player.
- **Release checks ([#77](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/77)):** the next release is blocked if it promotes a runtime floor to a role estimate again. The older version triggered on seven players, including one whose pinned price hid the broken production input. The birthday review is advisory, not an automatic reprice.

## What is still an open model question

A current [FantasyCalc offense comparison](https://fantasycalc.com/trade-value-chart) used the requested 12-team, 2-QB, 0.5 PPR, no-TE-premium format with 337 exact shared ID/position rows. It corroborated that Rudolph's old rank was conspicuous, but remaining rank disagreements are not data bugs by themselves. [Dynasty Dealer's public IDP board](https://www.dynastydealer.com/rankings/idp) is a blended market, not exact LOG IDP scoring. Neither source overwrites the LOG model. Recommendation: keep recording comparable pre-trade quotes and evaluate proposed model changes against later LOG results; keep evidence of a stronger formula separate from these factual fixes.

### Reproducing the audit

The browser quote replay uses the pre-audit revision and the two reviewed quote ledgers. On the deployed app's exact served HTML and roster script, it found 9 changed static prices and 15 changed hydrated prices (645 unchanged), identically in all three hydration orders. Run `node scripts/validation/trade_full_quote_browser.cjs` with Playwright/Chromium and the pre-audit revision available in the checkout.
