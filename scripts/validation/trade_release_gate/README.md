# Targeted price-release guard

Diffs static, canonical Trade Calculator prices on one explicit as-of day.
Run this before shipping a **targeted** raw production, team or role update.
The allowlist must name every change with an exact Sleeper ID and unchanged
primary position. Values, raw multipliers, roles and team/fallback team diffs
must match the reviewed record. It fails if any other canonical row changes
or if a named FV move exceeds the configured (at most 35%) cap. Owner anchors,
global valuation controls, draft-pick scales, stable IDs, age inputs and
unmodeled raw multiplier entries must be unchanged.

```sh
python3 scripts/validation/trade_release_gate/check_targeted_trade_fv_delta.py \
  --as-of 2026-12-17 --base-html /tmp/canonical-base.html \
  --candidate-html index.html --allowlist /tmp/approved-static-deltas.json
```

An empty `players` object is appropriate for a UI-only change:

```json
{"max_fv_relative_change": 0.35, "players": {}}
```

For each allowed name, replace the corresponding entry with
`{"id":"exactSleeperId","position":"WR","deltas":{"value":[3000,3300],"raw":[0.6,0.66]}}`.
Use only the affected fields. `role`, `team` (canonical row) and
`fallback_team` (legacy team lookup) are also supported as exact before/after
pairs. Use null for values not present in an input row. The input and output
are read-only.

This is an independent static snapshot check, not an automatic deploy button
or browser test. A release still needs the repository regression suite,
its roster-loading and saved-quote checks, and a verified deployment.
A broad model successor requires a different formal review.
