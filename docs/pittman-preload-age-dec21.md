# Match Michael Pittman Jr.'s pre-roster age to the verified roster

Exact only: Sleeper ID 6819, WR. The committed Sleeper cache gives 1997-10-05, and [Pittsburgh's official profile](https://www.steelers.com/team/players-roster/michael-pittman-jr/) shows age 29. The embedded pre-roster record was still 28. Mirror the canonical age into the Free Agent Board with the existing sync. Do not alter the production input, position weight, availability, formula, package or pick premium.

At 2026-12-21T05:40:00Z against production c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2, the full quote release test changes exactly one of 565 unloaded values (3,708 → 3,427) and none of 661 loaded values in each of the three roster load orders. The full repository suite passes. This is data-load parity, not the separate review-only 2,228 forecast-based reprice.
