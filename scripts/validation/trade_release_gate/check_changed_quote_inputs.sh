#!/usr/bin/env bash
set -euo pipefail
base_ref=${1:?Supply a baseline git revision}
root="$(git rev-parse --show-toplevel)"
cd "$root"
# Roster data is hydrated into the executable player DB, so a JSON-only
# refresh can move FV just as changing calculator code can.
if git diff --quiet "$base_ref" -- index.html data/league_rosters.json data/my_roster.json; then
  echo 'No scheduled quote inputs changed.'
else
  bash scripts/validation/trade_release_gate/run_quote_release_check.sh "$base_ref"
fi
