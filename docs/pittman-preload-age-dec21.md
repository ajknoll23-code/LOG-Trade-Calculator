# Match Michael Pittman Jr.'s pre-roster age to the verified roster

Exact only: Sleeper ID 6819, WR. The committed Sleeper cache gives 1997-10-05, and [Pittsburgh's official profile](https://www.steelers.com/team/players-roster/michael-pittman-jr/) shows age 29. The embedded pre-roster record was still 28. Mirror the canonical age into the Free Agent Board with the existing sync. Do not alter the production input, position weight, availability, formula, package or pick premium.

At 2026-12-21T05:40:00Z against production c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2, the full quote release test changes exactly one of 565 unloaded values (3,708 → 3,427) and none of 661 loaded values in each of the three roster load orders. The full repository suite passes. This is data-load parity, not the separate review-only 2,228 forecast-based reprice.

## Full-board follow-up

Another parity pass found 175 exact identity/position rows whose embedded and hydrated metadata differ; 11 had a different quoted price. The staged repair brings 163 independently verified whole-year ages and one already-verified RB birthday into the pre-roster source. The other ambiguous cases are not inferred or changed. Primary source cross-checks: [Cleveland roster](https://www.clevelandbrowns.com/team/players-roster/kc-concepcion/), [Tampa roster](https://www.buccaneers.com/team/players-roster/rueben-bain-jr/), [Carolina roster](https://www.panthers.com/team/players-roster/chris-brazzell-ii/), and the [New England pre-season player register](https://static.clubs.nfl.com/image/upload/patriots/yb8umrfvuietqb3ffeqw.pdf#page=3) for Jam Miller's birthday, cross-checked against his exact current Sleeper record. Where date sources disagree but the whole age agrees, only the whole-year age is changed.

This now reconciles 11 pre-roster values to their established post-roster values, not just Pittman. No already-hydrated value, production input, owner pin, pick or package rule moves. Exact 5 release tripwires concern static-to-hydrated parity only and are attached to the draft for review.

| Player | Pre-roster before | Now matches hydrated |
| --- | ---: | ---: |
| Luther Burden | 3,562 | 3,929 |
| Omar Cooper | 1,929 | 2,228 |
| Kevin Winston | 2,090 | 2,511 |
| James Pearce | 1,502 | 1,753 |
| Byron Murphy | 2,539 | 2,847 |
| Brian Thomas | 3,189 | 3,542 |
| Michael Pittman | 3,708 | 3,427 |
| Kc Concepcion | 2,111 | 2,445 |
| Rueben Bain | 1,958 | 2,269 |
| Chris Brazzell | 578 | 701 |
| Jam Miller | 846 | 995 |
