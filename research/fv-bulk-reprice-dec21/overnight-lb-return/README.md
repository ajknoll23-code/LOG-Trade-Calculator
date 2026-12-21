# How much of a temporary linebacker role survives a starter's return?

**Decision:** Treat Trotter's 1,714 as a full-opportunity scenario only. It is not a justified unconditional dynasty price. He averaged 21.15 LOG points across five healthier games when either Baun or Campbell was out, versus 2.58 across six games when both played defensive snaps. His W15 game was strong, but Baun still did not play. It did not observe the other state.

This [snap-history replay](LB_RETURN_DEC21.json) asks a narrow historical question after identifying relief episodes on an exact club schedule: when a regular LB goes from 80% or more in four of the last five team games to 10% or less in two games, and a previously ≤35% backup clears 70% in both, how many snaps does the backup see in three games after the regular comes back? “Back” means two of the three follow-up games at 60% or more. The study distinguishes no recorded snaps from a bye and excludes known same-week other-club conflicts. It does not infer injury, cause, or a player's probability of getting a starting job in 2027. The narrower comparison deliberately excludes edge-only position codes in PFR and still cannot prove every generic LB has the same assignment.

| Matched historical same-club cases | Games in relief | First three return games | Kept at least 60% across those three |
| --- | ---: | ---: | ---: |
| Primary, 2018–25 (5 episodes) | 93.2% | 22.5% | 0/5 |
| Primary, separate 2023–25 read (3) | 100% | 27.3% | 0/3 |
| Broader sensitivity, 2018–25 (19) | 84.3% | 33.4% | 2/19 |
| Broader sensitivity, 2023–25 without W17–18 outcomes (9) | 84.9% | 31.5% | 0/9 |

The direction is a useful warning, not a player-specific probability or a precise prior. Only 5 of 25 initially qualifying primary relief starts had a sufficiently observed same-club return and three follow-up games. Cases in which the starter never returns are not dragged to zero. Among the four primary cases whose backup appeared in all three post-return rows, average was still 26.8%. One nonspecific 2026 source ID found in multiple clubs in older archives is treated as conflicting in any relevant window. Public historical inputs are [nflverse/PFR counts](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts) joined to the [schedule archive](https://github.com/nflverse/nfldata/blob/master/data/games.csv); 2026 is scoped only through W14 and kept separate from the historical sample. Four deterministic clock/identity/availability tests pass.

Run `python relief_role_return.py <source-dir-with-games-and-snap-2018-through-2026.csv> <report.json>`; tests: `python -m unittest -v` here. No usage or price changed.
