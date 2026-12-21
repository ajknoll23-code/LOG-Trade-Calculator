# Which LOG package rules actually passed?

**Exact scope audit, no deployment.** Read the shipped [Python V1.7 monitor](../../scripts/validation/package_adjustment_exact_live_oos_v1_7.py), its [release manifest](../package-adjustment-production-candidate-v1/prospective/release_manifest_v1_7.json), [V6 deployment receipt](../package-adjustment-v6/production_deployment_v1.json), and frozen [V4](../package-adjustment-v4/package_vote_challenges_v4.json) and [V6](../package-adjustment-v6/prospective_evaluation_v1.json) records. The independently extracted Python formula matches the stored JSON contract exactly.

| Case | What was tested and what currently happens |
| --- | --- |
| One for one | There is no consolidation adjustment. |
| One against two meaningful players | The older V3/V5 layer was controlled-live for a narrow, near-balanced package, through **60/40**. It was not superseded by V6. |
| One against exactly three players | V6's near-cubic rule passed **1,800 held-out votes** within six composition profiles and four “biggest piece vs. target” bands. Its loss was **0.615 vs. 0.672** for the earlier shape model. This is positive evidence in that studied cohort, not for all one-for-three deals. |
| Three meaningful players outside V6 | The older V4 fallback checks the shape but **omits the relative total of the package to the target**. It can apply to exactly three or to a larger raw basket if the extra pieces are below its material threshold. Its 100 historical examples actually ran from **1.750× to 2.150×** the target, not from 1.0×. |
| Four meaningful pieces, many-for-many, or any pick | Unsupported by the current adjustment. Raw totals are shown; that doesn't mean the tool learned how to price that consolidation. “Meaningful” starts at **6%** of the single target. |

**The Jeanty case was V4, not V6.** When Fields was 1,510, the total of 7,006 was **0.996×** Jeanty's 7,035, and the biggest player in that package was **0.455×** Jeanty. V6's lowest studied anchor is 0.70 (tolerance ±.035). The fallback had the right proportions *within* the package but no requirement that the total or leading piece be anywhere near the experimental values. It awarded its fixed multiplier of **2.051×**, creating **7,395.45** of extra weight.

## Targeted tests, not a release decision

On 49,000 seeded native-engine offers, and every original study challenge:
- Turning V4 off removed the Jeanty bonus but altered **5/100** original V4 challenge outputs. The other 95 are already handled by V6 under today's formula, and all 504 V6 prospective examples stay untouched. It is not the same as preserving prior evidence.
- Restricting V4 to its original relative range plus the frozen generator tolerance (**1.715–2.185×**) removed the Jeanty bonus and preserved **all original 100 V4 and 504 V6 output rows**, and every tested V3/V5 two-piece result. But the hard range boundary created **another 7,394.45 margin jump** at a different offer. Do not ship the hard gate as a complete fix.
- A 0.20-wide gradual outer collar also removed the Jeanty bonus and preserved both old study catalogs exactly. It avoids the abrupt newly introduced ratio cutoff, but one tested step still made the added player's side **1.78 points worse** for a 1-point higher quote, and the old composition boundaries remain. Do not call it monotone or complete.
- With the unsupported fallback removed for the named example, the calculator is left with **7,035 vs. 7,006 raw**. That supports saying “Jeanty leads raw by 29,” not assigning a new premium or endorsing the package as equally desirable. Wider trade types still lack a fresh confirmation test.

The lower-risk user-facing fix is [draft #115](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/115), which flags the exact source of the jump without changing a price or verdict. Do not hide the lack of calibration by letting raw arithmetic stand in for a validated consolidation verdict. A replacement should be jointly monotone, show a separate raw total, and earn independent evaluation by package type; until then, avoid a rollout based only on either a hard guard or a smooth taper.

[Python and exact manifest equality](PYTHON_SCOPE_RECEIPT.json) · [Native JS comparisons, including both new edge witnesses](V4_SCOPE_RESULTS.json).

## Why the two-for-one adjustment also needs separate repair

[The V5 evidence file](../package-adjustment-v5/evidence_hardening.md) found the 55/45 and 60/40 cells usable for a controlled overlay; 65/35 and more unequal versions did not qualify. Still, the interpolated current **1.133×** bump at 55/45 introduces an algebraic problem *inside* its supported range, even with no on/off cutoff:

- Holding the smaller asset fixed, moving from about 52.3/47.7 to 55/45 raises the package sum by only about **6.0%**. The legacy multiplier rises **13.3%**, which **lowers** the package score. With Jeanty at 7,035 and a companion at 3,200, raising the larger package asset from **3,511 to 3,512 lowers** its normalized score **4,228.58 → 4,227.73**. This trade remains inside the old scope both times.
- As long as the 52.3/47.7 anchor is preserved, the 55/45 factor cannot exceed **1.05994×** if improving either player may never hurt the package. If one added FV must also never move the package score by more than one, a piecewise-linear normalized score caps the 55/45 factor around **1.03116×** in the Jeanty example.
- Two constructed score curves satisfy those requirements on their stated interior domain; the stricter one passes more than 99,000 generated valid one-FV probes. This is a meaningful candidate for the two-piece branch, but it changes predicted direction on 22 of 204 admitted original catalog questions, and is not yet an empirical replacement. Do not extrapolate to 65/35+, nor let a new eligibility cutoff recreate the same problem when crossing into or out of 60/40.

Let (p) be the larger share, (S) the package sum, and let the proposed package score be (S g(p)). Marginals are (g+(1-p)g') and (g-pg'). Enforcing both in ([0,1]) gives an explicit safe interval for the slopes; impose it independently on each linear segment. This proof is for two pieces at a fixed target value inside the admitted composition interval. [Quantitative audit and indicators](V5_INNER_MARGINAL_RESULTS.json).
