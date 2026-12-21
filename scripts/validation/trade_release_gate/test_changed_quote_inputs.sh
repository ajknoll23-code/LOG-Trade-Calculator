#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
git init -q
git config user.email fixture@example.invalid
git config user.name 'Scheduler fixture'
mkdir -p data scripts/validation/trade_release_gate
printf 'same\n' | tee index.html data/league_rosters.json data/my_roster.json data/unrelated.json >/dev/null
cat > scripts/validation/trade_release_gate/run_quote_release_check.sh <<'SCRIPT'
#!/usr/bin/env bash
printf '%s' "$1" > gate-ran
exit ${EXPECT_GATE_STATUS:-0}
SCRIPT
git add .
git commit -qm fixture
bash "$here/check_changed_quote_inputs.sh" HEAD
test ! -f gate-ran
printf 'unrelated\n' >> data/unrelated.json
bash "$here/check_changed_quote_inputs.sh" HEAD
test ! -f gate-ran
for f in data/league_rosters.json data/my_roster.json index.html; do
  printf 'changed\n' >> "$f"
  rc=0
  EXPECT_GATE_STATUS=7 bash "$here/check_changed_quote_inputs.sh" HEAD || rc=$?
  test "$rc" -eq 7
  test "$(cat gate-ran)" = HEAD
  git restore -- "$f"
  rm gate-ran
done
printf 'Verified the scheduled gate detects both roster files, calculator changes, and propagates a review block.\n'
