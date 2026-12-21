# LOG overnight review: role labels and the reprice

**Nothing deployed.** [Review the combined no-reprice build (#111)](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/111). It shows verified playing time and LOG points separately, uses the same verified player in Position Leaders and Add Player, stops editorial labels from moving a canonical price, and refreshes a saved basket atomically. All 565 static and 661 hydrated quotes stayed unchanged. The same usage view can now take a verified weekly data-only update, instead of needing a code change to move past W14. The 1,628 public Free Agent Board outputs, 25 repo regression groups and actual mobile/desktop browser tests passed. Alternatively, review narrower #106 display, #110 pricing-input separation, or #103 saved-quote changes individually, not in addition to this same stack.

The help text and summary now distinguish season workload from short-term snap changes. The [legacy Team Needs audit](overnight-team-needs/README.md) is explicitly separate: that depth heuristic still uses historical tags, not price or verified usage.

## Reprice decisions

| Player | Live FV | Best review result | Why |
| --- | ---: | --- | --- |
| **Bryce Young** | 3,946 | **4,259** model center; **4,210–4,350** review band | 19.39 LOG PPG and 97% snaps through W14, QB job runway and same-format pricing context. No role relabel. The broader QB method lost its newest full holdout. [QB draft](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/107) |
| **Jeremiah Trotter Jr.** | 852 | **1,714 if the bigger role sticks**, not an unconditional quote | With at least one of Baun/Campbell out he averaged 21.15 LOG points and 97.2% of snaps in five healthy appearances; with both on the field he averaged 2.58 and 13.0% across six games. His per-snap scoring was broadly similar. [IDP draft](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/108) |
| **Alex Anzalone** | 2,407 | **Keep 2,407** in this review | 99% of defensive snaps is full-time, but 9.9 LOG PPG and 63rd of 74 comparable LBs on per-snap scoring does not earn an elite bonus. |
| **Emmett Johnson** | 1,077 | **1,428 peer test**; hold publication | There is more production than his fallback recognizes, but one carry in each of the last two W14-or-earlier games. [Offense study](overnight-sparse-offense/README.md) |
| **Justin Jefferson** | 3,663 | **4,239 review candidate** | High target demand survived removal of his biggest recent game; efficiency did not. Compare at equal availability and leave Nico unchanged. [Receiver study #113](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/113) |
| **Michael Pittman Jr.** | 3,427 | **2,228 review candidate** | The reduced post-injury snap count understates his return, but targets per snap were already down before IR and remain below 2025. [Receiver study #113](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/113) |
| **Jeanty and Bijan** | 7,035 / 7,810 | **Keep both** | Removing the literal Elite-linked youth policy abruptly cuts their quotes. An age-aware forecast has some support; a fixed replacement premium does not. [RB draft](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/109) |

The 77-price [Week 14 test board](W14_REPRICE_DEC21.md) remains research, not a ship list. No model validated absolute trade prices for everyone. The strongest measurable changes were specific: check an individual production or job change, leave uncertain or unstable roles provisional, and keep raw Fair Value separate from the package verdict. A targeted package stress test still creates extreme jumps; refreshing saved quotes together eliminates mixed-price writes but not the underlying premium cliff. [Boundary and cutover results](overnight-release-check/README.md)

The native browser also verified an exact four-asset case where a partial price refresh reverses the verdict even though full old and new books agree. The #111 check rejects a wrong ID without writing any part of the basket. The independent [identity review](overnight-identity-resolution/README.md) verified 13 scoring rows for Trey Smack and 12 for Keldric Faulk after resolving one tackle-definition conflict, but preserved the original import and prices.

The [joint named-case replay](overnight-named-book/README.md) verifies Bryce, Jefferson and Pittman together with all other quotes unchanged; Trotter is a separate conditional arm. The [historical linebacker return check](overnight-lb-return/README.md) offers an independent reason not to price relief snaps as permanent: mean usage fell from 84% to 33% across 19 broader historical episodes once the regular returned. These are descriptive cases, not a personal probability for Trotter.

One separate [provisional-price audit](overnight-prior-retirement/README.md) found an unusually clear relative error: Malachi Fields is 1,004 and Deion Burks 1,676 despite Fields outscoring Burks more than threefold even after taking away Fields’ two best games. He also outscored Burks in 10 of 11 weeks where both had verified offensive snaps; the lead survives removing receiving touchdowns and any two weeks. A budget-neutral native test at 1,510 / 1,170 corrected that order with other prices unchanged. These are review levels, not validated point prices.

An [exhaustive two-player cutover test](overnight-pair-cutover/README.md) found that moving Fields and Burks less reduces overall verdict churn but does not remove the package cliff: the biggest premium jump was about 7,569 FV even when testing the two at parity. This is why the relative-price correction and the package rule must be reviewed separately.

The [broad order audit](overnight-rank-inversions/README.md) found 84 close, same-position rank flips. Both internal point models favored the new order in 69, the old order in 10, and split in 5. That clarifies where the bulk proposal needs pair-by-pair review; it isn't an external out-of-sample result.

A separate [time-ordered role forecast](overnight-role-persistence/README.md) improved next-game and next-three snap probability in 2024 and 2025 using actual usage only. That supports further validation of a short-term workload cue, not a dynasty-price adjustment.

## Next approval

Approve the **no-reprice build** first if the usage and guardrail changes look right. Keep numeric candidates in review until the Week 15 refresh has a complete slate and we can show what the new results actually change. The [closed-week replay runner](overnight-week15-guard/README.md) stages fresh evidence without changing a price. The initial [Week 15 preflight](overnight-week15-guard/WEEK15_PARTIAL_PREFLIGHT_DEC21.json) found 15/16 final scores and incomplete PFR snaps, so it did not alter the W14 draft. The named Bryce (32.70) and Trotter (22.25 while Baun was still out) official W15 points support inspecting their cases, not sneaking a partial extra game into the model.

**Optional package-warning draft:** [#112](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/112) tests exact safe-range cutoff examples the corners miss. It changes only the sensitivity evidence shown to the user, not the production verdict, premium, or prices. [Proof and limits](overnight-package-proof/README.md).
