# Where the older role labels still have an effect

The [no-reprice build #111](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/111) makes playing time and player Fair Value separate. The distinct **Team Needs/pre-post trade depth count** still uses historical depth tags as a heuristic, and the draft labels it as such. It does not make that heuristic an FV input or an observed usage finding.

In a read-only test of the exact current quote board and 12 league rosters, a one-player edit crossing the older “counts for quality depth” boundary moved the depth count for all 528 scoped roster rows, moved the Thin/Balanced/Surplus tier in 183 of those intentionally adversarial edits, and changed zero canonical quotes. Fifty-eight team/position cells can cross a tier in these tests. Those are sensitivity counts, not number of actual mistakes.

Example: Jordan Howden's quote stays **718**. His usage says **48%** over 11 active games and **100%** in the last three. Mechanically changing his old label to “Starter” would change the separate team DB card even though toggling a label is no new football evidence. Conversely, putting “Starter” on Alex Anzalone increases that same kind of depth count without changing his **2,407** quote. Short-term workload and future lineup depth should be benchmarked separately before replacing the team heuristic; don't replace its word ladder with another snap-only ladder.

[Exact scope and examples](TEAM_NEEDS_ROLE_SCOPE_DEC21.json); run `node role_scope_scan.cjs <reviewed-calculator-folder> <out.json>`. Neither Team Needs nor prices were changed in this scan.
