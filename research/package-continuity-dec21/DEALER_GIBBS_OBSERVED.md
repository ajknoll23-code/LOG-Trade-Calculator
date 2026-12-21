# Dynasty Dealer readback: same Gibbs example, different input prices

Observed December 21, 2026, from the interactive [Dynasty Dealer Superflex calculator](https://www.dynastydealer.com/trade-calculator/superflex) with SF selected and TE Premium off. This is a public market comparison, not LOG IDP evidence. No vote, league login or offer was submitted.

| Package received against Gibbs | Raw listed package | Dealer's adjusted package | Dealer's adjusted Gibbs | Gap |
| --- | ---: | ---: | ---: | ---: |
| Bryce Young | 5,858 | 5,858 | 11,387 | 5,529 |
| Young + Justin Jefferson | 13,641 | 10,850 | 11,387 | 537 |
| Young + Jefferson + Pat Freiermuth | 16,270 | 10,918 | 11,387 | 469 (slightly uneven) |

Dealer listed the singleton at 9,614 and displayed a 1,773 singleton star bonus. Adding Freiermuth at 2,629 helped the package by 68 in that two-to-three sequence; it did not trigger a giant opposite-side bonus. Conversely, our staged Young move switches on a 9,983.60 legacy bonus against a 10,083 raw LOG package, producing a large apparent gap. The 469 Dealer gap is 4.12% of its larger adjusted figure. **The raw prices also differ materially:** Dealer starts with a 1.692 package-to-singleton ratio for this example; LOG starts with 1.062 after the candidate reprice. Comparing labels does not isolate formula quality or establish that LOG should copy those numbers.

This is what “fires similarly” means operationally: keep player FV explicit, give progressively less credit for package pieces, and do not let a change to a stronger package make that side worse via a cliff in the opposite-side bonus. The slope-bounded monotone candidates satisfy the latter property; the fresh near-parity LOG vote test still determines which haircut is justified. See [Dealer's methodology](https://www.dynastydealer.com/methodology) and [LOG's archived candidate results](MONOTONE_LEARNING.md).
