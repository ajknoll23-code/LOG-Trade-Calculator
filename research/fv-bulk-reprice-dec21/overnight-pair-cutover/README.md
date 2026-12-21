# How sensitive is a two-player reprice?

Research only. Keeps Malachi Fields plus Deion Burks at a combined **2,680 FV**. The lower/mid/upper steps are test coordinates, not estimates of either price. Uses the actual #111 engine and the frozen exact-ID baseline. No live changes, roster changes, or package changes.

| Fields / Burks | 1-for-1 player verdict changes | 1-for-1 generic pick verdict changes | 1-for-2 player verdict changes | Reversals despite same raw favored side | Worst premium move |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,340 / 1,340 (parity) | 301 | 43 | 198,757 | 22,637 | 7,569 |
| 1,425 / 1,255 | 326 | 49 | 225,996 | 25,235 | 7,569 |
| **1,510 / 1,170** | 353 | 52 | 249,049 | 26,533 | 7,569 |
| 1,595 / 1,085 | 378 | 55 | 268,531 | 27,487 | 7,569 |
| 1,676 / 1,004 (swap) | 413 | 60 | 287,468 | 30,962 | 7,569 |

Totals per scenario: every unique 1-for-1 player comparison with at least one of the two names (1,303); 54 unchanged hypothetical pick tiers per name (108); and each singleton vs. unordered pair of unique exact-ID players with at least one of the two (1,271,403). The baseline contains 653 uniquely identifiable player quotes. Counts are **not league trade rates**: these permutations deliberately include absurd deals, and all contain a repriced name. No pick premium activated.

**Readable counterexample.** Dezhaun Stribling (2,337) vs. Barion Brown + Deion Burks (3,352 old; 2,846 in the review). The pair leads raw in both books, first by 1,015 then by 509. The calculator suddenly credits a 1,034 premium to Stribling, flipping the verdict from strong for the pair to slight for Stribling. The largest observed cliff (Gibbs vs. Burks + Oronde Gadsden) does not flip the winner: a 506 raw move removes a 7,569 package credit.

**Decision:** correct the usage display separately; keep the WR order correction in review until closed W15 receipts. Smaller movements do reduce broad verdict churn but do not cure the existing package cliff, even at parity. Before publishing any numerical move, inspect the raw value and adjusted verdict separately; use the optional #112 package-range warning as a warning, not a fix to the formula. Do not choose a player's price solely because it avoids selected hypothetical verdicts.

Reproduce from the [#111](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/111) checkout: run [the native quote replay](../overnight-named-book/README.md) to generate the frozen exact-ID `stress.json`, then `node exhaustive_pair_cutover.cjs <absolute-111-checkout> <stress.json> <output.json>`. [Full receipt](PAIR_CUTOVER_STRESS.json).

## Is the ordering supported without their best games?

Matched on the same numbered weeks using exact Sleeper IDs and verified positive offensive snaps for both players, not on optimistic games or arbitrary replacement for missing rows. Fields beat Burks in **10 of 11** paired weeks. He averaged **7.45 vs. 1.45 LOG PPG** in those weeks and **8.86 vs. 6.73 targets per 100 offensive snaps**. The mean paired lead is still **3.11 PPG** under the harshest leave-any-two-weeks-out case after removing all receiving-TD points from both players. Giving more weight to newer weeks at half-lives of 2, 3, 5 or 8 weeks kept the same scoring direction with or without receiving touchdowns. Burks' snap share rose in the late weeks, but scoring hasn't followed yet. This does not control opponent, quarterback, health, or long-term role retention and does not set the size of the reprice. The W15 one-point tie is outside this frozen file.

[Exact paired weekly receipt](PAIRED_WR_FORM_DEC21.json) and [replay script](paired_receiver_form.py).
