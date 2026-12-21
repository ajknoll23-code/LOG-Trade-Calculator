# Candidate reprices tested together in the actual calculator

Research only, not a production valuation file.

| Asset | Current W14-epoch quote | Native review scenario | Decision |
| --- | ---: | ---: | --- |
| Bryce Young | 3,946 | 4,259 | Closest candidate to release; freshness and job evidence, not a role-label boost. |
| Justin Jefferson | 3,663 | 4,239 | Review upward; current target demand and market ordering emphasize the gap, but newest model did not improve on the simplest scored baseline. |
| Michael Pittman Jr. | 3,427 | 2,228 | Review downward; both parties of the injury absence had ~7.8 targets per 100 snaps vs 12.1 in 2025. The exact markdown is uncertain. |
| Jeremiah Trotter Jr. | 852 | 1,714 | Conditional on the recent bigger role sticking, **not** included in the three named cases. |
| Nico Collins / Alex Anzalone / Emmett Johnson | 5,490 / 2,407 / 1,077 | unchanged | No forced order reversal, no snap-only bonus, and no upgrade off two late one-carry games. |

Inverting the actual continuous formula at the W14 review quote clock produced the exact targets through all three hydration sequences and the actual static model. Only the selected three, or the selected four in conditional mode, change. Owner pins and other quotes stayed fixed. These coefficients are **test coordinates**, not statistically estimated production rates. The [native receipt](NAMED_NATIVE_RECEIPT.json) records exact positions and IDs. The combined case uses an isolated copy of the calculator; it does not change the website or market guides.

Behavior under the current package rule differs from the individual quotes. Every named player was tested straight up against all 652 other exact player IDs and all 54 hypothetical pick tiers, plus every two-piece player combination from the current exact book with the named asset on either side. Each named actor has 212,226 anchored 1-vs-2 packages and 424,452 cases where the named actor is one of the two. Cases overlap between actor lists and the broader all-asset availability counts do not reflect offers managers would actually make.

- The three-case book changed the one-for-one verdict in 87/652 Bryce, 207/652 Jefferson, and 319/652 Pittman pairings. No player-only premium applied to any matchup against a pick; individual pick values did not move.
- Example: Roquan Smith vs. Jefferson + Jihaad Campbell. Raw both times favors the two-player side (6,303 before, 6,879 after vs. 5,188). The existing premium goes from about 2,986 to zero, reversing the adjusted verdict. A separate Gibbs example retained the same winning side through a 7,539 premium change. These are synthetic engine tests, not accepted trades or recommended offers.
- No blanket change. Approve or review numerical moves explicitly and keep package sensitivity separate from player valuation. Apply any accepted changes together to saved trades, rechecking all current identities and input ages.

Reproduce from the reviewed #111 checkout: `node native_named_reprice_review.cjs <absolute-calculator-dir> <new-output-dir>` and then `node exhaustive_named_pairs.cjs <absolute-calculator-dir> <new-output-dir>/stress.json <result.json>`. [Full package stress receipt](NAMED_EXACT_PAIR_STRESS.json). For the independent football evidence see [Bryce #107](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/107), [Jefferson/Pittman #113](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/113), and [Trotter #108](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/108) plus [historical role reversion](../overnight-lb-return/README.md).
