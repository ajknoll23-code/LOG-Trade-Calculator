# Reproduce the two-year Fair Value study

All runners in this directory are research-only. The original build, public FV, pin rules, roster and price gates are not imported by the calculator. The only runnable production component used was the existing read-only quote receipt extractor.

Python 3.12, NumPy, pandas, SciPy and scikit-learn. Exact bytes of mutable upstream snapshots and canonical LOG weight file are in the receipts. Compare hashes before expecting an exact reproduction from refreshed feeds.

```bash
bash download_multiyear_inputs.sh /path/to/public-inputs
export OPENBLAS_NUM_THREADS=1
python multi.py /path/to/public-inputs --features /tmp/proxy.pkl --detail /tmp/proxy.csv --shadow /tmp/proxy-shadow.csv
python exact.py /path/to/public-inputs /path/to/public-inputs/raw --features /tmp/proxy.pkl --proxy-forecasts /tmp/proxy.csv --exact-features /tmp/exact.pkl --detail /tmp/exact.csv --shadow /tmp/exact-shadow.csv --out exact2-receipt.json
python cadence.py /path/to/public-inputs /path/to/public-inputs/raw --cache /tmp/cadence.pkl --out cadence2-receipt.json
python structure.py /tmp/exact.pkl /path/to/public-inputs/draft.csv /path/to/public-inputs/players.csv --out structure2-receipt.json
python health.py /path/to/public-inputs /tmp/exact.pkl
python elite.py /tmp/exact.pkl --out elite2-receipt.json
python exposure.py /path/to/public-inputs /path/to/public-inputs/raw --cache /tmp/exposure.pkl
python promotion_gate.py /tmp/exact.csv
python compact_receipts.py
python -m unittest -v test_backtest.py test_multi.py
```

The board verifier uses the frozen exact shadow output and the public [one-year forecast comparison from PR #99](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/99). To reproduce the quote input, run Node.js on a clean checkout of main commit `c3edf3f5cfe3c47747dbd08f9ae7f1ab19e2a8a2`:

```js
const fs = require('node:fs');
const q = require('./scripts/validation/trade_release_gate/check_quote_release.cjs')
  .replay(process.cwd(), '2026-12-21', '2026-12-21T02:56:00Z')['league-first'];
fs.writeFileSync('/tmp/frozen-quotes.json', JSON.stringify(q.map(({key,id,pos,fv,anchor}) => ({key,id,pos,fv,anchor}))));
```

Then in the study directory:

```bash
python dynasty_board.py comparison-2026-w14.csv /tmp/exact-shadow.csv /tmp/frozen-quotes.json multiyear-board.csv > board-receipt.json
python case_stress.py /path/to/public-inputs /path/to/public-inputs/raw /tmp/exact.pkl multiyear-board.csv --current-cache /tmp/current-use.pkl
```

To grade, keep the output panel exactly as published and provide 2027 and 2028 `stats-YYYY.csv`, official matchup-independent Sleeper stats in `YYYY-W.json.gz` form and the full game schedule. Run the grader only after both regular seasons finish. No speculative grading of partial seasons.

```bash
python forward_grade_two.py multiyear-board.csv games.csv /path/to/official-gzip /path/to/nflverse \
  ../player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json
```

For a separately labelled earlier result, add --year-one-only. That grades the **first-season component only** after the complete 2027 schedule. Do not use a first-season result to claim the two-year target has been confirmed. This alternative was exercised end-to-end on completed historical game receipts strictly as a grader test, not as predictive evidence for today's board.

See [COVERAGE.md](COVERAGE.md) for the separately verified 251-player IDP eligibility comparison, and [FOLLOWUP.md](FOLLOWUP.md) for package stress, cadence, identity and rank-resolution diagnostics. These do not alter the original forward comparison.
