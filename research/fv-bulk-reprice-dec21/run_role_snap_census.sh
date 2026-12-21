#!/usr/bin/env bash
set -euo pipefail
main="$(cd "${1:?pinned calculator checkout}" && pwd)"
src="$(cd "${2:?public source directory}" && pwd)"
out="${3:?new output directory}"
[ ! -e "$out" ]
mkdir -p "$out"; out="$(cd "$out" && pwd)"
cd "$(dirname "$0")"
test "$(git -C "$main" rev-parse HEAD)" = 621384bc79e47c7fae27e2c8269ca8b3b54c2541
node role_label_shadow.cjs "$main" "$out/inputs.json" --full-board
node full_quote_capture.cjs "$main" "$out/quotes.json" --replay-at 2026-12-21T06:29:00Z
python audit_role_snap_census.py "$main" "$src" "$out/inputs.json" "$out/quotes.json" "$out/census.csv" "$out/receipts.json"
