# Why live completed trades do not validate broader package adjustments

The archived tracker contains 27 completed trades. Sixteen occurred before the exact V6 release at 2026-09-23 00:30 UTC. **Every one of the 11 later trades included a pick.** Nine resolved in their archived pretrade data, while two have an unresolved player quote and were not scored. Therefore zero qualified for the player-only V6 live test. The comparison is not an empty-workflow artifact or evidence that one package size is in itself better.

## What we can learn from the nine newer resolved trades

This is a retrospective development check, not an exact-ID or out-of-sample release gate. Each player keeps the value and position recorded in the same strictly pretrade snapshot. The audit checks the old name-keyed receipts and does not invent missing IDs: eight of the nine cases lack snapshot-carried player IDs, and one snapshot was more than 24 hours old. For each undefined pick tier, vary early/mid/late independently using that same snapshot's round table and season discount. The archived mid value reconciles in each instance. Do not substitute eventual draft slots or current player values.

- Keeping picks at face value, only **one** deal can distinguish the tested players-only nonlinear models from raw sum: a 3-player side against 3 players plus a pick. All three candidate models increased absolute disparity for all three possible pick tiers. It is not a singleton consolidation case.
- Letting the models haircut picks as well makes five deals responsive. A mild rank taper reduced absolute disparity in four across every tested tier and was mixed on the fifth (10 of 27 tier assignments closer, 17 farther). An aggressive cubic model changed the leading side across possible tiers in three trades, versus two for raw sum.
- There is just **one** resolved post-release player for player-plus-pick trade, and none of the corresponding 1-for-3 shape. The player-for-player-plus-pick result alone cannot distinguish a package premium from a change in draft-pick pricing or explain what the managers preferred.

Closeness to equal FV is only a descriptive diagnostic. Accepted trades provide neither equal-value truth labels nor rejected comparisons. The tier assignments are possibilities, not extra observations; do not weight a deal more heavily for involving more picks. No candidate earns a numeric release, and this does not reset the existing prospective taxonomy or maturity gate. Keep collecting clean price-and-identity receipts and blinded comparisons by package shape.

Reproduce from repository root with `node research/package-continuity-dec21/mixed_archive_sensitivity.cjs`. Output: `MIXED_ARCHIVE_SENSITIVITY.json`.
