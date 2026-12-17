# 2027 LOG: final regular-season pick tiers

The 2027 tier lookup is locked to the published `data/league_rosters.json` at `6f674d88fc1f75c1b3074a227859bdd676f4123e`, synced 2026-12-16 UTC. All 12 teams have 28 recorded decisions. The existing ordering rule is unchanged: reverse regular-season standings, then total points scored. The update does not use playoffs, current pick ownership for tiering, or a new exact-slot pricing curve.

| Original roster | Prior tier | Locked tier | 2027 R1 |
|---|---|---|---|
| 3 | Late | Mid | 4,658 → 5,076 |
| 12 | Mid | Late | 5,076 → 4,658 |

Rounds 1–6 for these two originals are the only 12 moving prices in the 216-entry franchise/round/year matrix. The current holder of a traded pick is still driven independently by its ownership snapshot. The verified fixture places roster 12’s 2027 first with roster 8; it prices at 4,658 using roster 12's tier. Hypothetical pick price inputs and the 2028–29 defaults do not change.

The regular scheduled pipeline may continue updating roster data. When the input is different, it will verify the exact locked receipt and HTML tiers, return a dedicated preserve status, and not reprice using the newer input. A corrupted or missing receipt, or drift in deployed HTML tiers, fails closed. The lock applies only to this league and 2027 draft; advancing the league/config to another source season is still an explicit operation.

To reproduce the locked receipt, put the exact pinned source at `data/league_rosters.json` in a temporary checkout and run `python3 scripts/projections/draft_slot_projection_pipeline.py --write-index`. A subsequent unauthorized replacement is not an ordinary data refresh. Review any correction or rollback in one commit spanning the index, receipt, and lock.
