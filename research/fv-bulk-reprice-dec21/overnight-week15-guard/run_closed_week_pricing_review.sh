#!/usr/bin/env bash
# Compare with the frozen W14 policy on the same native quote book. No live writes.
set -euo pipefail
repo="$(cd "${1:?frozen published calculator checkout}" && pwd)"
closed="$(cd "${2:?closed-week review artifacts directory}" && pwd)"
out="$(realpath -m "${3:?new output directory}")"
week="${4:?comparison week 15 through 18}"
study="$(cd "$(dirname "$0")/.." && pwd)"
[[ "$week" =~ ^(15|16|17|18)$ ]]
test ! -e "$out"
test "$(git -C "$repo" rev-parse HEAD)" = 621384bc79e47c7fae27e2c8269ca8b3b54c2541
test -z "$(git -C "$repo" status --porcelain --untracked-files=no)"
test -z "$(git -C "$study" status --porcelain --untracked-files=no)"
[[ "$out" != "$repo/"* && "$out" != "$closed/"* && "$out" != "$(git -C "$study" rev-parse --show-toplevel)/"* ]]
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
at=2026-12-21T06:29:00Z
node "$study/full_quote_capture.cjs" "$repo" "$tmp/quote.json" --replay-at "$at"
node - "$repo" "$at" <<'JS' > "$tmp/native.json"
const path=require('node:path'),[root,at]=process.argv.slice(2);
const x=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs')).replay(root,at.slice(0,10),at);
console.log(JSON.stringify(x['league-first']));
JS
mkdir "$tmp/out"
python "$study/propose_full_reprice.py" "$repo" "$tmp/quote.json" "$tmp/native.json" "$tmp/w14.json" "$tmp/w14.csv"
cmp "$tmp/w14.csv" "$study/W14_REPRICE_BOARD_DEC21.csv"
# A partial or inconsistent week exits before the boundary probes or output writes.
python "$study/propose_full_reprice.py" "$repo" "$tmp/quote.json" "$tmp/native.json" "$tmp/out/book.json" "$tmp/out/book.csv" --week "$week" --bundle "$closed/football-inputs.json" --preflight "$closed/closed-week-preflight.json"
python "$study/overnight-week15-guard/compare_weekly_books.py" "$tmp/w14.json" "$tmp/out/book.json" "$tmp/out/cut-comparison.json" "$tmp/out/cut-comparison.csv"
node "$study/w14_reprice_replay.cjs" "$repo" "$tmp/out/book.json" "$tmp/out/native-quote-parity.json"
python - "$tmp/out/book.json" "$tmp/stress.json" "$tmp/out/native-quote-parity.json" <<'PY'
import json,sys
from pathlib import Path
raw=json.loads(Path(sys.argv[1]).read_text())
proof=json.loads(Path(sys.argv[3]).read_text())
expected=sum(bool(r['delta']) for r in raw['rows'])
if proof['blocked'] or proof['staticVsLoaded'] or any(proof['sizes'][m]!=expected for m in ('league','league-first','personal-first')):
 raise RuntimeError('native price parity blocks approval: '+json.dumps(proof))
rows=[dict(id=r['id'],key=r['key'],pos=r['pos'],baseline=r['baseline'],proposal=r['proposal'],unbalanced=r['unbalanced'])
    for r in raw['rows'] if r['reason']!='identity_not_safe']
assert len(rows)==653 and len({r['id'] for r in rows})==653
Path(sys.argv[2]).write_text(json.dumps(rows)+'\n')
PY
node "$study/wr_live_package_stress.cjs" "$repo" "$tmp/stress.json" proposal unbalanced > "$tmp/out/verified-player-package-stress.json"
node "$study/pick_and_boundary_stress.cjs" "$repo" "$tmp/stress.json" proposal unbalanced > "$tmp/out/verified-pick-and-package-stress.json"
mkdir "$out"
cp -a "$tmp/out"/. "$out"/
echo "Compared closed Week $week to frozen W14. No production changes."
