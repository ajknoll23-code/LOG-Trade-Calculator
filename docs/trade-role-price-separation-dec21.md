# Separate canonical Fair Value from display role labels

**Draft only. No quote or pick value is proposed to change.** The display work in [#106](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/106) is independent. This draft changes where the price gets its inputs: a label such as “Elite” or “Rotational” is no longer a numeric input for the exact canonical quote. Selecting a different assumption for an explicit What-if has its existing effect.

## What replaces the old ladder

- Independently measured production still takes precedence over a lower provisional floor. An under-supported estimate already on the public board is explicitly carried as a dated numeric prior, not presented as measured production, player ability or an owner pin.
- A new measured input below a legacy floor can retire the prior only through a separate, exact-ID reviewed successor: ID, position, raw coefficient and settled timestamp must match a committed hashed review receipt. There are **no successors in this change**. Proof syntax and digest checks are not a grant of deploy authority. A tiny raw increase no longer falls off the previous legacy floor.
- The separately audited RB youth policy is carried as a per-player numeric-policy flag, not linked to a tag. The inferred age premium is not validated for new players. Preserve Jeanty, Bijan and other current prices while the [RB evidence #109](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/109) is reviewed. Gibbs's pinned price and existing underlying diagnostic are also preserved.
- Two source-proven free-agent quote bindings preserve existing prices rather than crossing an unverified alias: [Cam Miller](https://www.packers.com/team/players-roster/cam-miller/) (Sleeper 12688, Packers QB), [Harold Perkins Jr.](https://www.atlantafalcons.com/team/players-roster/harold-perkins-jr/) (Sleeper 13555, Falcons LB). Both were reconciled against the committed exact-ID free-agent feed and player cache on name, position, birth date and team. This is not a new PFR/Sleeper snap link or a real-data promotion. Cross-key or wrong explicit IDs cannot borrow a guarded prior.

## Proof

- All **565 static quotes** and **661 hydrated quotes** stayed byte-for-value equal to the pinned public quote replay across all four entry/load modes. Owner price pins, picks and package logic were not changed. The **1,628 public Free Agent Board output rows** and Python's **565 full static snapshot records** also matched the old baseline.
- The Node test tried all seven label values on every canonical loaded player (4,627 mutations); Python did it independently for the static board. The real mobile/desktop Add Player test repeated Emmett Johnson's quote after an Elite metadata edit and still returned the same exact ID and **1,077**. It also tested a stronger **synthetic** production input to prove that the numeric change, not the new label, can move a quote. That is not an Emmett reprice or a real successor.
- Invalid/stale/future-dated and wrong-ID/position/raw prior retirement receipts are rejected; legacy raw steps are monotone. The canonical Python snapshot generator, Free Agent mirror and quote gate share the same verified pathways. The whole repository regression suite passed **25 groups**.

Recommendation: ship the display by itself when approved; review this price-neutral migration separately; run complete Week 15 replacement evidence and package/cutover checks before approving any numerical reprice.
