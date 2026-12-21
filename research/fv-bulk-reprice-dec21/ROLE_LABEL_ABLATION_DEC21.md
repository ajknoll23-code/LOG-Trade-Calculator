# Remove blanket role labels from canonical trade pricing

**Recommendation:** Replace the pricing logic behind the labels, not the actual usage data. Keep depth chart, starts, snap share, dropback share, involvement and confidence visible. No calculator or Player Finder production files changed in this review.

## What the current formula actually does

1. The broad role tag usually does **not** replace a measured production input. Bryce Young is an example: Rotational to Every-Down makes no difference at the same raw input, 0.5929497931. But moving only his tag to Elite raises the multiplier to the Elite floor and the price from **3,946 to 4,344**, with no new evidence.
2. If production is absent or falls under special low-history rules, a label can become the production estimate outright. There is already a scope-limited exception that correctly prevents depth chart changes from promoting runtime-only floor quotes.
3. A separate **Elite-only young-RB age premium** can change a price even when an RB has measurable production. Simple role removal also removes this mathematical rule; don't describe the result as better player valuation without a replacement test.

## Native replay (research only)

Pinned published revision `621384bc79e47c7fae27e2c8269ca8b3b54c2541`, 661 loaded quotes, three hydration orders. Counterfactual editing of just the role field across the seven named tags changed at least one quote for 401 players; these extreme edits show sensitivity, not that 401 actual prices are wrong. Real owner-pinned prices were kept fixed.

| Test | Loaded quotes changed at their existing tags | Consequence |
| --- | ---: | --- |
| Remove the label overrides only where production exists above the floor | 3 | Ashton Jeanty 7,035→5,305, Bijan Robinson 7,810→7,541, Kool-Aid McKinstry 3,110→2,845 |
| Remove all label inputs and use the existing low-data floor mechanically | 80 | All cuts; 77 at the fallback edge in addition to the 3 above. Example: Michael Penix Jr. 2,503→1,073. Not a release proposal. |

The literal full removal makes all 661 values invariant to edits to the role label while preserving player ages, verified DOBs, positions, owner pins and underlying raw inputs. The three hydration orders agree. No initial-to-loaded value mismatches in the replay. Bryce remains 3,946 under both ablations: the stale production input is a separate issue. This is functional proof of the coupling, not proof that the revised price amounts are valid. What-if assets were not changed.

## Migration and acceptance criteria

- **Measured regulars:** calculate player contribution from timestamped LOG scoring and measured opportunity. Separate starting/playing probability, conditional usage and efficiency; combine only once so an injury return or a label embedded in a source isn't double-counted. Refresh stale production inputs without elevating a player to Elite as a workaround. Bryce is the first QB case: use verified dropbacks/starts, separate multiple-season forecast, same-position peers, and reserve the newest completed slate for a comparison.
- **Sparse-history players:** specify an explicit position-specific prior and uncertainty using verified participation, draft capital where relevant and comparable historical cohorts. Preserve the existing quote as a dated provisional hold until that replacement passes; do not turn missing data into zero ability or a universal low floor. Keep rookie/backup and kicker priors distinct and review what players move when no validated estimate exists.
- **Young RBs:** validate a continuous alternative with timestamped age/production cohorts. Keep this change separate from QB work and require incumbent comparison by holdout plus reviewed impacts on existing young-RB tiers. Taking Jeanty down 1,730 is not an incidental UI fix.
- **Release gates:** a change to a display-only role string can never move FV; exact identity and owner pins survive; opening/loaded and all three load orders agree; pick values stay fixed; native package and saved-quote refresh tests pass. Report ranks and evidence on a complete held-out window, including missing-data and role-change cohorts; if trade calibration is weak, report ranges and keep the new values in review.

Reproduce from this directory: `node role_label_shadow.cjs /path/to/pinned/main /tmp/role-label-shadow.json`. [Fixture and full results](ROLE_LABEL_ABLATION_DEC21.json).
