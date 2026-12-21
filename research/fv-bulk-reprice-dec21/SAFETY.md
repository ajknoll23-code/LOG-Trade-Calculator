# Why not publish the reprice yet?

These tests were added after the first draft. They are a release-safety appendix, not additional price evidence.

## Entire 1-for-2 book

Enumerated all **122,656,875** distinct exact-ID one-player-for-two-player offers from the 627 eligible non-kicker assets in the stress fixture. This gives coverage of the finite quote universe without claiming all offers are realistic. The optimized two-piece arithmetic was checked against the full production application on 99,524 old/new offer fixtures and uses the same floating-point evaluation order and thresholds.

The conservative 138-price candidate changes 1,494,708 verdict labels (about **1.22%** of all permutations). If the pre-reprice *raw* sides start within 25% of each other, it changes 969,783 of 23,417,134 (about **4.14%**). The largest premium change in this 1-for-2 universe is **6,146 FV** on a 20-FV raw margin move; that highest-magnitude example did not flip the favored side. The original README's 5,771-FV flipping witness is a separate 1-for-3 case. Do not use any of these percentages as expected LOG trade rates.

## Mixing quote revisions

In the same 36,000 seeded offers, enumerating the 12,588 relevant partial swap combinations uncovered **92** old/new agreement cases with a different result on some mixed-version basket; **14** can even favor the opposite side. An example: Javonte Williams vs Rico Dowdle and Tank Dell favors the two-player side on both whole boards; refreshing the Dowdle pair alone makes the interim basket strongly favor the one-player side. This is a synthetic canary and not a claim that a live user saw this result.

A separate browser/handler regression demonstrates that the current saved-quote refresh can update a matched quote even when another stale exact identity is unresolved. An all-or-none verified refresh is a sensible release prerequisite. It does not fix discontinuous package arithmetic or validate the 138 prices. On subsequent rollout, keep one explicit quote version per basket, preserve older saved receipts, compare both raw and adjusted totals, and do not mutate pick ownership.

## A package taper was worth testing, but not bundling

An experimental taper fades the existing supported adjustment to zero near the composition, apex, package-piece and meaningful-piece boundaries. It does not increase any premium or turn unsupported shapes into supported ones. Its smoothstep ramps stay in the positive, already calibrated region; the V4/V6 overlap is blended so that switching modes does not reintroduce the cliff. Stock formula untouched; numerically tested limits and 4,000 randomized offers.

- The existing **5,771 FV** package jump falls to **2 FV** in the tight version, and the test stays on the same favored side.
- The tight version **also changes 1,041 baseline verdicts before any reprice** in the 36,000 scenarios. Worse, rerunning the original 1,800 frozen V6 preference ballots reproduces the published .615360 held-out log loss, but tight taper worsens the worst of the original 24 cells by .05945, beyond the earlier .03 comparison bar. Overall loss is marginally better (.61417), which is not a fresh confirmation. Medium and wide variants worsen overall loss (.66945/.77908). No taper was tuned to these ballots.
- This is why the taper is **not** a fix approved for production. A noninvasive saved-quote guard is much safer to stage than a package formula change.

## Can we identify which proposed neighbors are more reliable?

The extra rank-calibration test used fully mature targets only (training origin at least three years before each 2021–23 evaluation origin). Across 2,709 hypothetical eligible near-value comparisons using prior-football-score rank as price proxy, the stronger simple slope improved mean log loss from .517 to .497, and all extra features only nudged it to .494. Those numbers describe future **football rank** on a proxy quote curve, not probabilities that the exact prices should change. Direct transfer to 2026's next-three-week outcome performed worse on log loss; do not show a numeric confidence number to users.

## Reproduction

```sh
node exhaustive_two_piece.cjs ../.. "$OUT/guarded-scenarios.json" swap_guarded_strict_current > "$OUT/exhaustive-two-piece.json"
node smooth_package_shadow.cjs ../.. "$OUT/guarded-scenarios.json" "$OUT/mixed-boundary.json" > "$OUT/taper-sensitivity.json"
node taper_vote_diagnostic.cjs ../.. "$OUT/taper-sensitivity.json" > "$OUT/taper-old-votes-diagnostic.json"
node release_mix_audit.cjs ../.. "$OUT/guarded-scenarios.json" swap_guarded_strict_current > "$OUT/release-mix.json"
node --test smooth_risk.test.cjs
python pair_quality.py "$OUT"
```

Published evidence is aggregate only; no voting identities or ballots are reposted. [Full safety receipts](SAFETY_RESULTS.json). Nothing in this directory is imported by the calculator.
