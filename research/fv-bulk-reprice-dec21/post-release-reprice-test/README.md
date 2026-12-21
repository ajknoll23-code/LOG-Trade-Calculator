# Reprice test on the calculator running now

**Nothing deployed.** Applied each review candidate to temporary copies of the [published calculator code](https://github.com/ajknoll23-code/LOG-Trade-Calculator/commit/df5d327895e50964eb9d90ae4bf6008f58ef37e6) and tested before making any recommendation. The W14 price board rebuilt byte-for-byte on the new role-label code. Tests preserve exact player identities and owner pins, and compare all pricing modes, not only the initial screen.

| Candidate | Hydrated prices moved, in all 3 load orders | Verdicts changed across the same 36,000 fictional player offers | Package bonus turned on or off |
| --- | ---: | ---: | ---: |
| Full W14 proposal | 77 / 661 | 2,632 | 725 |
| Earlier 10-player pilot | 10 / 661 selected in the common replay | 595 | 163 |
| Bryce, Jefferson, Pittman, Fields and Burks | 5 / 661 | 360 | 103 |
| Same five plus conditional Trotter | 6 / 661 | 441 | 141 |

No unintended moves or opening-vs.-loaded discrepancies in the native 77-player test. The five targeted cases and six with Trotter were also checked together in the native calculator, not merely overlaid in the offer harness. These are tests of mechanics and sensitivity, not an estimate of how often people will offer these trades.

- **A smaller batch limits the number of affected offers, not the size of an individual jump.** In the shared stress test, Jeanty vs. Coby Bryant + Jalen Pitre + Malachi Fields went from slight Jeanty to strong Jeanty when Fields gained 506 FV. The three-player side went from 6,500 to 7,006, closer to Jeanty’s 7,035, but the existing bonus added **7,395** to Jeanty. The smaller candidate still trips the underlying threshold. All 54 generic pick prices stayed fixed, with zero player-only package premiums in the mixed tests.
- **Real LOG trades don’t settle the numbers.** Of 95 archived trades, only seven two-team, player-only deals with players on both sides had every asset still exactly quoted. Using today's prices on those seven historic offer shapes, the broad proposal affected two and flipped neither verdict; none included any of the six targeted names. Today's prices aren't retroactive trade-date quotes. This test cannot validate what league mates would pay.
- **Week 15 is incomplete.** A fresh preflight found 15/16 finals, New England–Kansas City pending, and 24 completed club-games still missing PFR snaps. The complete-week runner refused to produce a new repricing board. Individual score checks (Bryce 32.70 and Trotter 22.25 while Baun was still out) are not new dynasty-price validation.

**Recommendation:** Keep both boards in review. Start the next evidence check with Fields over Burks and Bryce; treat the exact amounts as test values. Keep Trotter conditional. The smaller slate is easier to review but the package cliff still needs a separate decision. The full W15 refresh is already queued.

### Reproduce

Using checked-out head `df5d327`, run [the W14 capture and price proposal](../run_w14_reprice.sh) commands individually with the same frozen timestamp (its combined wrapper expects the original W14 commit). Then use the named and provisional pair native scripts in [the named study](../overnight-named-book/README.md) and [two-WR study](../overnight-prior-retirement/README.md) to create temporary inputs. Run `replay_combined_named.cjs <absolute-calculator> <named-native.json> <pair-native.json> <out.json>`, `build_common_offer_matrix.cjs <reprice.json> <named-native.json> <pair-native.json> <out.json>`, then the repository's offer stress scripts with `broad earlier_ten named_five named_with_conditional`. The real-offer check takes the same files plus the exact checkout.

Receipts: [77-player replay](BULK_NATIVE_RESULTS.json), [named replay](COMBINED_NATIVE_RESULTS.json), [shared player offers](COMMON_PLAYER_OFFERS_RESULTS.json), [mixed/pick scenarios](COMMON_PICK_OFFERS_RESULTS.json), [archived offer shapes](REAL_TRADE_SHAPE_RESULTS.json), [W15 check](WEEK15_PREFLIGHT_RESULTS.json).
