# Three-player reprice: roster-constrained package risk

The [three-price candidate](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/116) passes exact player-quote release tests. It does **not** pass an end-to-end test for relying on the existing adjusted trade verdict. The package formula itself has not changed. Moving the player inputs can select a very different branch in that formula.

## Exact counterexample on the archived active rosters

The December 20, 2026 17:34:53 UTC roster snapshot placed Jahmyr Gibbs on one side of a feasible offer and Bryce Young, Justin Jefferson and Pat Freiermuth together on another. This is an example, **not** a submitted trade.

| | Gibbs raw FV | Package raw FV | Gibbs-side package bonus | Native verdict |
| --- | ---: | ---: | ---: | --- |
| Current | 9,497 | 9,770 | 0 | Fair Trade |
| Young proposed +313 | 9,497 | 10,083 | 9,983.60, old V4 fallback | Strongly favors Gibbs |

The raw verdict is fair both times. Adjusting Young by +313 improves the package's raw value but turns on a 9,983.60 bonus for the *other* side. Changing the display scale will not fix this. A second deal runs the other direction in size: Fields +351 turns on a 7,365.11 V5 bonus for Gibbs against Fields and Sanders. That particular example is already strongly tilted before and after; it confirms a different legacy cutoff, not a close offer.

Added each named asset through the native picker, loaded frozen official IDs, and verified both cases on baseline and candidate at **320, 390 and 1280 px**: twelve exact browser replays with zero page errors. See [browser receipts](REPRICE_ROSTER_BROWSER.json).

## Exposure on that snapshot, not a rate of real offers

- 438 exact ID quotes among 439 active roster slots. Young and Fields were active; Burks was not on any archived roster and therefore does not enter this owned-player sweep.
- **671,526** unique one-for-two and one-for-three constructions containing an active updated player and using players held by opposite teams in the frozen board. Not all would be proposed by managers. Picks, IR/taxi, waivers and league calendar restrictions are not modeled.
- **43,727** of those had a package raw sum between 85% and 115% of the singleton before or after the update. In **1,071** of that subset the adjusted verdict changed even though the raw verdict label did not. Most of those changes involved the supposedly better-supported V6 branch, so a V4-only warning cannot cover all of them. These overlap many times across sources; they are not independent samples.
- Lowering the adjustment is not a reliable remedy: in the same fixed near-even cohort a **5-FV** change alone could shift bonus by **3,051**, and **25 FV** could shift it by **9,984**. These are worst cases, not predictions or rankings. Zero bonuses were changed on the live site.

Recommendation: preserve the price-only draft, but do not confuse green quote tests with a trustworthy adjusted verdict. When the existing model and raw prices disagree, show both clearly before asking anyone to rely on the reprice. A broader numeric package schedule still needs unspent league evidence from mixed picks, many-for-many trades and the two common consolidation sizes.

Reproduce: capture the current quote fixture against the pinned base (see this directory README). Set a baseline repository checkout at `df5d327895e50964eb9d90ae4bf6008f58ef37e6` and exact candidate checkout at `1729f42e04f1f58076a2034358322eb9a67367d9`. Run:
```sh
node reprice_roster_replay.cjs <baseline> <frozen.json> <candidate>/research/reprice-first-three-dec21/CANDIDATE_REVIEW.json
CHROMIUM_PATH=<chromium> node reprice_roster_witness_browser.cjs <baseline> <candidate>
```
