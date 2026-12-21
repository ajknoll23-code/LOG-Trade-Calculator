#!/usr/bin/env bash
set -euo pipefail
repo="$(cd "${1:?detached main checkout}" && pwd)"
out="${2:?new output directory}"
[ ! -e "$out" ]
mkdir -p "$out"
out="$(cd "$out" && pwd)"
cd "$(dirname "$0")"
[ "$(git -C "$repo" rev-parse HEAD)" = 621384bc79e47c7fae27e2c8269ca8b3b54c2541 ]
at=2026-12-21T06:29:00Z
node full_quote_capture.cjs "$repo" "$out/quote.json" --replay-at "$at"
node - "$repo" "$at" <<'JS' > "$out/raw.json"
const path=require('node:path'),[root,at]=process.argv.slice(2);
const x=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs')).replay(root,at.slice(0,10),at);
console.log(JSON.stringify(x['league-first']));
JS
python propose_full_reprice.py "$repo" "$out/quote.json" "$out/raw.json" "$out/reprice.json" "$out/board.csv"
node w14_reprice_replay.cjs "$repo" "$out/reprice.json" "$out/native.json"
python - "$out" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]); z=json.loads((p/'reprice.json').read_text())
v=[dict(id=r['id'],key=r['key'],pos=r['pos'],baseline=r['baseline'],proposal=r['proposal'],unbalanced=r['unbalanced'],
        focused=r['proposal'] if r['reason'].startswith(('documented','individual')) else r['baseline'])
   for r in z['rows'] if r['reason']!='identity_not_safe']
assert len(v)==653
(p/'scenario.json').write_text(json.dumps(v))
PY
node wr_live_package_stress.cjs "$repo" "$out/scenario.json" proposal unbalanced focused > "$out/package.json"
node pick_and_boundary_stress.cjs "$repo" "$out/scenario.json" proposal unbalanced focused > "$out/pick.json"
