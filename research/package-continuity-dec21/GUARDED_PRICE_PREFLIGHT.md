# Reprice release stress: enforce an explicit review of package effects

This preflight summarizes **price-input risk**, not the accuracy of a trade grade. It reads the two exact quote receipts and code revisions, verifies population and position unchanged, and only compares the same frozen roster snapshot. A supported targeted release changes at most eight values; a bulk release needs its own broader replay.

- On the [guarded build](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/117), limiting combinations to raw ratios 85–115% of the singleton before or after reprice leaves **43,727** hypothetical two-team, player-only offers. The quality and prevalence of those offers is unknown.
- **1,071** raw verdict bands stay unchanged while the package-model band changes. More directly, **2,151** cases have an adjusted margin move in the opposite direction from the raw net move by at least 2% of its larger side (minimum 100 FV). This is a known legacy formula issue, not evidence the three intrinsic quotes are wrong.
- In 1,791 of those wrong-way cases, the newly adjusted label disagrees with raw and the split headline is applicable. In the other **360**, the final labels agree even though the underlying margin moved the wrong way; a display guard is not a mathematical fix.
- The 9,983.60 Gibbs example remains the largest warning in this near-parity sweep. The guarded browser renders both verdicts on phone and desktop, preserves the numerical receipts, while keeping Bryce's individual quote at the staged 4,259 FV.
- Stand-alone quote and guard identities are pinned; PR #117 stages both atomically. It includes no learned curve, reprice number beyond the three, shadow metrics, or saved-refresh preview. Nothing has been committed to the production branch.

Reproduce:
```sh
node preflight_price_package_interactions.cjs <base-calculator> <candidate-calculator> <old-full-quote-replay.json> <new-full-quote-replay.json>
```
The runtime receipts must match each checkout's `HEAD` and index hash. The cap guards running time and is not a release threshold. If a release-worthy headline conflicts with a high-risk package result, hold the publish or show the two bases clearly and hold the numerical package model pending a focused test.
