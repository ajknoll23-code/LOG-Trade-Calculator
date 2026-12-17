# LOG Week 15: verified quarterback role change

The older model still carried Daniel Jones as an Indianapolis starter, even
though Atlanta signed him to the practice squad on Dec 1 and elevated him
as a backup for Week 14. The timestamped Week 15 roster and depth snapshot,
and the team's active-depth announcement, support updating the role input
to Depth and the team fallback to Atlanta. This changes the Trade Desk quote
from 4,672 to 3,800 on the release-day fixture. Joe Burrow remains 4,648.

The estimate keeps two thirds of the incumbent production input. The other
third uses an explicitly optimistic reserve scenario (25% starting chance,
18.53 active-game PPG if starting, three PPG otherwise, and a 10% easier
replacement benchmark). This scenario is a conservative stress assumption,
not our prediction of any season or a conversion from market price. It
protects Jones's longer-run optionality while correcting the stale role.

Validation: timestamps were cut at least 24 hours before kickoff. Using W1–
8 training, W9–14 depth-chart probabilities outperformed prior-game QB
persistence (Brier 0.059 vs 0.101 over 522 candidate QB rows); 158 of 174
listed QB1s logged a majority of offensive snaps. No primary-QB starts
occurred in 150 verified prior-week developmental roster transitions.
Missing status and unverified snaps were not turned into zero.
Neither result predicts Jones's 2027 starting odds. Recheck after a
documented role change, rather than applying an inactivity or injury penalty.

This release changes one model row only. It does not alter league scoring,
frozen studies, owner anchors, other QBs, or the pick scale. See the release
manifest for sources, numbers and proof. Replay from the repository root with:

```sh
git show 7ca027752b4d8080a4434b01507d0a67ee080803:index.html >/tmp/cal28-base-index.html
node model/releases/cal28-log-qb-role-followthrough-2026-w15-v1/verify_qb_role_delta.cjs /tmp/cal28-base-index.html
```
