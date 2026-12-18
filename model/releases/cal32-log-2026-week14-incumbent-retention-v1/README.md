# CAL32 · Six bounded fundamental-value candidates

Review candidate, not a deployment. The live comparison is against `7a711c4b90e831ac94599b798ce0bcde3cde6961`. The release preserves league scoring, roster identities, age curves, position weights, explicit owner prices, package adjustment and draft picks. The public free-agent board mirrors the same canonical numbers; this doesn't change the separate private Player Finder.

| Player | Current | Candidate | Reason |
| --- | ---: | ---: | --- |
| C.J. Stroud | 3,971 | 4,221 | 21.17 LOG points per active game across 13 games and verified starting workload; three aligned published market checks |
| Rashee Rice | 5,483 | 4,933 | 7.89 LOG points per active game across 11 games; the lower input still held with 2025 production retained in the estimate |
| Jaylen Waddle | 4,575 | 4,101 | 7.88 LOG points per active game across 13 games in Denver; 2025 added as a conservative prior |
| Xavier Worthy | 2,814 | 2,493 | 5.35 LOG points per active game across 13 games and lower sustained usage, not a single zero |
| Jared Verse | 4,200 | 3,701 | 5.52 LOG points per active game across 13 games in Cleveland despite starting; the stressed calculation retains 2025 production and youth is unchanged |
| Tyreek Hill | 2,473 | 2,329 | NFL confirms he is unsigned and unavailable for the rest of 2026, including playoffs; most of the prior input is retained for possible return |

## Price arithmetic

For the five still-active players, take two-thirds of the incumbent raw production input plus one-third of the stressed replacement-relative input. This uses the existing bounded target `clip(-0.10 + 0.75 × scoring/replacement, 0.15, 1.55)`. The stress drops the two games most favorable to the move, changes replacement by 10% against the move, preserves up to four game-equivalents of 2025 production, and halves non-pass TD points for increases. The separate 3,000-draw two-era screen supports each direction; it does not give a probability for the exact new price. No market score enters the arithmetic.

Hill uses a separate illustrative 50% return scenario at 15 points per opportunity game with 2 points otherwise, above his measured 2024 and 2025 active opportunity-game rates of 10.90 and 11.25. Of 35 comparable WR seasons ages 31–34 with no more than four measured offensive-opportunity games and established production, four regained a meaningful role the following year (six or more such games and at least a quarter of prior production per team game). The comparison groups include injury, role loss and retirement and aren't a personal prognosis. The 50% scenario intentionally exceeds their observed return rate, and the resulting value still preserves most of the old assumption. No blanket suspension feature activates. Revisit if Hill signs or his eligibility changes.

The report and [exact release audit](release.json) identify the primary team/NFL sources and why other cases were held. Exact scope is also in [allowlist.json](allowlist.json). Source data for the historical return check: [nflverse player stats](https://nflreadr.nflverse.com/reference/load_player_stats.html) and [player records](https://nflreadr.nflverse.com/reference/load_players.html).

## Verification

Use the pinned base file with `verify_quote_delta.cjs`, followed by the repository regression. The release test covers static, each roster feed alone, both orders and repeat orderings. It checks that exactly six players can move, preserves all 36 generic pick tiers and verifies current, stale and independently attached evidence. The sensitivity envelope is recentered, not refit. Do not merge if the base drift changes any exact quote or the recorded role evidence.
