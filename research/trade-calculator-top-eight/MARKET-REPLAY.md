# Market Value scale repair and weekly outlier replay

These are offline tools. Neither writes to the repo, fetches providers, changes
Fundamental Value, or deploys. Keep externally sourced data in private scratch,
not in a commit. Review the underlying provider's terms. Don't copy full KTC or
Dynasty Nerds boards; use manual, attributed examples if needed.

## Rebase the original LOG Market Value ordering

Run the existing repository dependency setup (the Market Value builder imports
requests), then:

```sh
python scripts/market/recalibrate_market_value.py --repo "$CHECKOUT" \
  --source "$ORIGINAL_VOTES_ARTIFACT" --as-of YYYY-MM-DD \
  --output "$PRIVATE_SCRATCH/market_values-review.json"
```

Archive the original artifact unmodified and use it again whenever exact FV
centers change, until a newly approved vote artifact supersedes it. Do not pass
a previous rebase as input. The date must equal the committed FV vintage. Code
first reconstructs the original archived rank-to-score mapping, then fits that
same rank ordering onto the current FV distribution. No votes are invented;
provider benchmarks do not participate in this repair. The browser's stale
center and exact identity guards remain in effect. The separate
scale_recalibration block records hashes and dates. Show the archive date in
the public UI if this is later approved for publication.

## Weekly outlier watch

Use a fresh verified checkout and matching local roster fixtures. With Node
Playwright installed, replay using installed Chromium (optionally set
CHROMIUM_PATH) at the real snapshot time:

```sh
node scripts/validation/capture_weekly_trade_quotes.cjs \
  "$CHECKOUT" "$AS_OF_UTC" "$PRIVATE_SCRATCH/market_values-review.json" \
  > "$PRIVATE_SCRATCH/quotes.json"
python scripts/validation/weekly_outlier_report.py \
  --quotes "$PRIVATE_SCRATCH/quotes.json" --as-of "$AS_OF_UTC" \
  --fantasycalc "$PRIVATE_SCRATCH/fantasycalc.json" \
  --fantasycalc-captured-at "$FC_CAPTURE_UTC" \
  --fantasycalc-format 12team-superflex-half-ppr \
  --statsguy "$PRIVATE_SCRATCH/statsguy.json" \
  --dealer-dir "$PRIVATE_SCRATCH" \
  > "$PRIVATE_SCRATCH/weekly-outlier-review.json"
```

Omit the third browser argument if no proposed Market Value is available.
Dealer files are named dealer-QB.json, dealer-RB.json, dealer-WR.json,
dealer-TE.json (official top-50 Superflex responses). Stats Guy needs the
complete Superflex dynasty board with standard TEP, 4-point passing TD and
balanced IDP bucket. FantasyCalc needs the half-PPR 12-team superflex dynasty
board; its raw array does not encode the query settings (attest only what you
actually pulled). Capture date is not the same as provider model revision.
Provider timestamps are checked for recency and against the review cut;
conflicts and duplicate IDs are excluded, not patched by fuzzy matching.

Default scope is all priced players; use --scope rostered for a roster-only
check, which changes cohorts and percentiles. Stable ID + same position are
required. Comparison uses rank within the shared source/LOG cohort, never
prices across unlike scales. A minority disagreement or single-source IDP is
a watch, not consensus. The optional --roles JSON is an explicitly curated
exact-ID evidence file (see role-receipts-example.json for shape). Verify
role dates and evidence before publishing excerpts. This is not a trigger
to update FV or Market Value.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover \
  -s scripts/validation -p test_weekly_outlier_report.py
```
