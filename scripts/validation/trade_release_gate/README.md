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

## Full runtime quote release check

Repo Regression Checks runs this on pull requests, using their merge base
and the candidate's committed roster receipts. Scheduled Data Refresh also
runs it before publishing changes to the calculator's HTML. It is read-only
with respect to prices. It does not intercept other direct pushes or stand
in for branch protection.

```sh
base=$(mktemp -d)
git archive BASE_SHA index.html data/league_rosters.json data/my_roster.json | tar -x -C "$base"
node scripts/validation/trade_release_gate/check_quote_release.cjs \
  --base "$base" --candidate . --as-of 2026-12-20 \
  --at 2026-12-20T21:35:00Z --out /tmp/quote-review.json
```

Use the same explicit UTC timestamp on both boards for market reviews and
current quotes, after both committed roster receipts. The report records
that instant. The exact-time path refuses future roster receipts and omits
a future birthday cache. Date-only calls preserve the older midnight replay
for drafted release exceptions; they are not a substitute for a current
quote comparison. A same-day roster captured after midnight can otherwise
bypass the browser's verified-birthday guard in a replay. The report covers the full
static database and the roster hydrations in both orders; it does not
call real-time feeds. Nonpositive or invalid quotes and new duplicate IDs
fail closed. The gate also rejects role-based promotions of runtime-only
production floors (missing or at most 0.15), even when an owner anchor keeps
the final price unchanged. Identity/position changes, removed static quotes and FV moves
of both 250+ FV and 15%+ require review. Exact unique IDs are preferred;
same-key comparisons without a unique ID are labeled as such. New entries
and departures from the roster-hydrated board are listed separately. Flags
show the before/after quote and age, role, production, and override inputs.
These thresholds are release tripwires, not evidence of predictive quality.

For intentional changes, save a dated review file at
`scripts/validation/trade_release_gate/reviews/YYYY-MM-DD.json` and include
it in the same PR for review. CI uses its UTC run timestamp unless the PR changed
one dated review file, in which case both boards are pinned to that
review date. Legacy files use a midnight UTC replay. A schema-2 file may
provide an explicit settled `replay_at` on that UTC date, with `records`
containing the same exact sign-offs. Future or conflicting timestamps fail;
this is for observed inputs that were not valid before midnight.
Each record includes an exact `signature` from
the report and a written `reason` for each sign-off. Sign-offs cannot
suppress invalid quotes, new duplicate IDs, or runtime floor-provenance errors. They approve only the
exact before/after pair and board, not a player or a broad price change.
Owner-approved prices have a separate exact policy ledger: adding, removing
or moving a pin even one point requires a reviewed signature, including a
pin on a player not currently rostered. The audit also requires that a
valid declared pin actually equals the canonical quote in every applicable
hydration; malformed or unapplied pins cannot be waived by a price review.
This protects commitments from market blends and input refreshes.

External rankings are optional and advisory. Pass a saved, permitted
snapshot with `--market /tmp/source.json` once per source. Example format:

```json
{
  "source": "provider-name",
  "asOf": "2026-12-19",
  "format": {"teams": 12, "qbSlots": 2, "ppr": 0.5, "tePremium": 0, "dynasty": true, "scope": "offense"},
  "players": [{"id": "9221", "pos": "RB", "value": 100}]
}
```

For IDP, use `"scope":"idp"` and `"idpScoring":"LOG"` only when the
source matches LOG scoring, not just because it offers a balanced preset.
Use only exact Sleeper IDs and primary positions. Percentile ranks are
computed within each shared position cohort (minimum 15 matches and five
distinct provider values). A 25-point gap is a review lead, not a
repricing instruction. One-source flags are labeled; agreement from
multiple sources is not independent validation. No external snapshots,
paid projections, or source data are uploaded by CI. The one-off offense
audit used [FantasyCalc](https://fantasycalc.com/trade-value-chart);
[Dynasty Dealer lists IDP rankings](https://www.dynastydealer.com/rankings/idp),
but its scoring presets are not automatically treated as a LOG match.


The quote-release report now also lists **birthday-input review leads** from the dated player cache. It requires one exact Sleeper ID on the hydrated board, normalized name agreement, an eligible position, and a real DOB. The comparison is as of the review day in UTC. This does not block releases, set an age, refresh a source, or recalculate prices.

### Scheduled roster data is a pricing input

The scheduled refresh runs the same quote gate if the calculator HTML, league roster JSON, or personal roster JSON is changed. A roster refresh is not exempt just because no model code changed. Ordinary player arrivals and departures continue to be reported as nonblocking roster coverage notices. Material price moves and structural failures stop the push with the gate's per-board report. This check does not use external market data, mutate quotes, or run for unrelated JSON updates.

During a deliberately corrupted-feed replay, an otherwise valid but incorrect same-ID DOB and whole-year age moved Amon-Ra St. Brown from 6,871 to 4,260 FV without editing the calculator. The reviewed DOB now stays in custody on exact canonical RB or non-RB identity and position matches in both roster hydration paths. Unknown or conflicting identities do not gain trusted DOB evidence. The corrected replay restored the verified age and had zero price differences in the static and three hydrated boards. This was a fault-injection test, not an incident on the public site.
