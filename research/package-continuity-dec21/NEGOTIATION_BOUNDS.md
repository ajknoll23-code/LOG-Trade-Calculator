# More useful package outputs without a made-up point estimate

These are isolated numerical checks, not current calculator recommendations.

## Mixed picks: estimate whether the model can even call a direction

For each side, blend two transparent policies between zero and one: keep picks at quoted face FV and aggregate only players, or run the same continuous V6 aggregation on every asset. Neither policy edits the underlying player or pick quote. Every point added to an asset changes its side by zero to one point, never in the wrong direction.

To bound the relative score, put one side's unknown tiers all late and the other side's tiers all early, then reverse. The score of a tier combination is affine in the blend. The ratio of two positive affine scores is monotone (or constant) on the blend interval, so its extrema are at the two endpoints. The resulting grade range is exact across the allowed tier and policy choices; it is not a probability or statistical confidence interval.

Only **four of nine** resolved mixed cases from the archive have a fixed direction under all these assumptions; only **three** have the same grade band. In the sole player-versus-player-plus-pick case, the ratio ranges from about **0.79 to 1.35**, crossing both favored directions. Two other trades have unpriced players and are excluded. A clear conditional display can say “depends on the pick slot and package policy,” not treat all mixed trades as solved. [Detailed bounds](MIXED_PICK_POLICY_BOUNDS.json).

## Do not call a fair-band cutoff an exact asking price

For the exact V6 rule, the add-on to reach score \(h\) is \(\max(0,h^q-\sum v_i^q)^{1/q}\). If the floor \(\min(fS,cT)\) in the soft bridge can itself reach \(h\), the alternative ask is \(\max(0,h/f-S)\). Take the smaller of valid asks. Checked **15,000** analytic inversion cases, including already-reached targets, without changing app code.

| Test Jeanty package (7,006 raw vs Jeanty 7,035) | Extra FV to reach 93% of Jeanty | Extra FV to reach 93.1% | Extra FV for exact equality |
| --- | ---: | ---: | ---: |
| Raw sum | 0 | 0 | 29 |
| Pure V6 shape-independent curve | 6,137 | 6,145 | 6,688 |
| 90%-credit bridge, floor capped at 93% of target | 264 | 6,145 | 6,688 |
| 90%-credit bridge, floor capped at 95% of target | 264 | 271 | 6,688 |
| 90%-credit bridge, floor capped at 100% of target | 264 | 271 | 811 |

The score can be smooth yet its inverse jump: the 93% bridge has a flat stretch exactly at the 7%-gap line. Do not use that version as an “even up” calculator. A cap of 95% avoids the awkward jump around the fair band, but not the strict parity ask. A cap of 100% allows an earlier tie without reversing the original favorite, but changes some original directional preferences to ties and has not been validated. In the next pilot, ask **which side** and separately **what asset would make it close enough**. [Exact inversion receipts](PACKAGE_FILL_NEEDED.json).

Reproduce: `node mixed_pick_policy_bounds.cjs` and `node package_fill_needed.cjs` from this directory.

### Smoother fair-band quote alternative

Using the soft minimum of the raw-credit floor and cap instead of the hard minimum smooths the add-on through the 93% line. For two positive numbers \(u,v\), the soft minimum is \((u^{-k}+v^{-k})^{-1/k}\). Its partial derivatives are \((H/u)^{k+1}\) and \((H/v)^{k+1}\), both between zero and one. Taking its maximum with the pure package score preserves those bounds. Setting \(u=.90S,v=.95T,k=16\) gives the Jeanty package **6,176** effective FV and requires hypothetical add-ons of **851** to reach 93% and **881** to reach 93.1%, rather than a several-thousand-point jump between those two targets. Still not an exact asking-price model: exact parity remains about 6,688. Verified 24,000 monotone basket changes and 72,000 inversions across four policies.

This smoother soft bridge preserves the V6 preference directions; the archived 1,800-vote test's log loss was .6395 vs .6238 legacy, and it did not beat raw on the V3 one-for-two slice. Increasing the cap to 1.00 approached .6912 on the V6 test. The practical product can disclose the fair band and uncertainty without asking for impossible filler. No new numerical schedule is justified for production yet. [Math fixtures](SOFT_PACKAGE_BRIDGE.json) · [Archive replay](SOFT_BRIDGE_ARCHIVE.json).
