# Offline LOG trade robustness certificate

**Research only.** No app code, point values, scoring, positional weights, existing packages, uncertainty ranges, or frozen studies changed. No market or league outcome claims.

## What is wrong now?

The live check tests one adverse corner: low on the leading side, high on the trailing side. That is not a worst-case proof if the consolidation premium switches on or off inside the same valuation range.

With one 5,000-FV player on Side A versus 2,700 and 2,200 on Side B (synthetic assets, independent ±10% ranges):

| Point | After-adjustment A | After-adjustment B | Verdict |
|---|---:|---:|---|
| Center | 8,371 | 4,900 | Strong A |
| Existing adverse corner | 7,262 | 5,390 | Strong A |
| Another allowed corner | 4,500 | 4,850 | Slight B |

At the third point the package is nearly even between its two pieces and falls outside the currently supported two-player composition envelope. The deployed checker therefore omits the premium. Values rounded for this table only.

## Candidate rule

- **Witnessed fragile:** at least one tested point loses the directional verdict. Report the exact point and whether it became fair or flipped.
- **Certified:** prove a conservative lower bound for the originally favored side and an upper bound for its opponent; require `0.93 × lower > upper` with a numerical guard. This preserves the existing 7% threshold without inventing a probability.
- **Unproven:** no tested witness and insufficient proof. Do not call it robust.
- **Not directional:** the center verdict is fair.

Only the singleton can receive a nonnegative adjustment. When that side is favored, use its raw lower bound unless the whole two-player box is proven within an eligible composition segment; then apply a proven minimum production multiplier. When its opponent is favored, upper-bound the singleton's premium using the largest deployed two-piece curve and overlay factors, or the maximum of those factors, the fixed V4 three-piece multiplier, and the V6 Hölder bound `3^(1−1/q)`. The bounds can be loose: they intentionally prefer “unproven” to false confidence. Points at corners and interior are used for diagnostics, never as proof.

The certificate is conditional on the supplied finite positive valuation ranges and the pinned engine. It is not a statement about how frequent trades flip, whether the ranges themselves are correct, or whether a package model is well calibrated.

## Reproduce

From repository root with Node (no dependencies):

```sh
node research/trade-robustness-shadow/trade_robustness_certificate.cjs index.html
```

If the working-tree index differs, pass a copy of `index.html` from production commit `df84a748d62dbac605e8e32b24f44a023a216781`. The runner enforces the byte hash of this deployed source, extracts its existing verdict and package functions, runs without network access, and writes only stdout.

A fixed-seed synthetic suite separate from the motivating fixture ran 1,600 cases and 299,950 stress points; this is **not** empirical holdout or real league-trade prevalence. The old rule called 853 robust; 321 of those had a fair or opposite verdict at some sampled point, including 267 with a corner witness (130 with a corner witness directly favoring the other side). The candidate certified 329, marked 764 witnessed fragile, 257 unproven, and 250 nondirectional. No certificate was contradicted by the diagnostic grid. Positive controls cover a simple one-for-one, a narrow eligible two-player premium, and picks without a package adjustment.
