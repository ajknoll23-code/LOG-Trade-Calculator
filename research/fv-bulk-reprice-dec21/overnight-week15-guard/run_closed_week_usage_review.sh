#!/usr/bin/env bash
# Never writes to the calculator checkout or changes live data.
set -euo pipefail
repo="$(cd "${1:?frozen calculator checkout}" && pwd)"
src="$(cd "${2:?populated independent public sources}" && pwd)"
candidate="${3:?new candidate output directory}"
week="${4:?closed Week 15 through 18}"
expected="${5:?independent official scheduled game count}"
asof="${6:?UTC rehearsal timestamp}"
census_revision="${7:?reviewed census code commit SHA}"
test ! -e "$candidate"
here="$(cd "$(dirname "$0")" && pwd)"
study="$(cd "$here/.." && pwd)"
[[ "$week" =~ ^(15|16|17|18)$ && "$expected" =~ ^[0-9]+$ && "$census_revision" =~ ^[0-9a-f]{40}$ ]]
[[ "$asof" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]]
test "$(git -C "$repo" rev-parse HEAD)" = 621384bc79e47c7fae27e2c8269ca8b3b54c2541
test -z "$(git -C "$repo" status --porcelain --untracked-files=no)"
test "$(git -C "$study" rev-parse HEAD)" = "$census_revision"
test -z "$(git -C "$study" status --porcelain --untracked-files=no)"
candidate="$(realpath -m "$candidate")"
[[ "$candidate" != "$repo/"* && "$candidate" != "$src/"* && "$candidate" != "$(git -C "$study" rev-parse --show-toplevel)/"* ]]
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
gzip -dc "$src/raw/2026-$week.json.gz" > "$scratch/week.json"
python "$here/scheduled_week_preflight.py" "$src/games.csv" "$scratch/week.json" "$src/snap-2026.csv" "$src/scoring.json" "$scratch/preflight.json" --require-complete --week "$week" --expected-games "$expected"
# Apply only the individually reviewed identity overlay to the staging inputs.
mkdir "$scratch/sources" "$scratch/census-sources" "$scratch/result"
for f in "$src"/*; do
  n="${f##*/}"; [[ "$n" == identity.csv ]] || ln -s "$f" "$scratch/sources/$n"
done
python "$study/apply_verified_identity_overlay.py" "$src/identity.csv" "$study/W14_IDENTITY_OVERLAY_DEC21.json" "$scratch/sources/identity.csv" > "$scratch/result/identity-overlay.json"
for item in games.csv identity.csv; do ln -s "$src/$item" "$scratch/census-sources/$item"; done
ln -s "$src/snap-2026.csv" "$scratch/census-sources/snaps.csv"
ln -s "$src/snap-2025.csv" "$scratch/census-sources/snaps25.csv"
# Use the same quote epoch as W14; never measure age-clock changes as data effects.
node "$study/full_quote_capture.cjs" "$repo" "$scratch/quotes.json" --replay-at 2026-12-21T06:29:00Z
node "$study/role_label_shadow.cjs" "$repo" "$scratch/role-shadow.json" --full-board
python "$study/build_features.py" "$scratch/sources" "$scratch/study" --current-cut "$week"
python "$study/player_input_refresh.py" "$repo" "$scratch/sources" "$scratch/study/current-forecasts.csv" "$scratch/study/current-actuals.csv" "$scratch/quotes.json" "$scratch/result/football-inputs.json" --allow-explicit-role-bridge --include-actual-only --week "$week" --observed-at "$asof"
python "$study/audit_role_snap_census.py" "$repo" "$scratch/census-sources" "$scratch/role-shadow.json" "$scratch/quotes.json" "$scratch/result/census.csv" "$scratch/result/census.json" --week "$week" --football-bundle "$scratch/result/football-inputs.json" --preflight "$scratch/preflight.json"
python "$study/overnight-usage-refresh/prepare_usage_snapshot.py" "$scratch/result/census.csv" "$scratch/preflight.json" "$scratch/result/census.json" "$scratch/result/usage" --source-revision "$census_revision" --as-of "$asof"
cp "$scratch/preflight.json" "$scratch/result/closed-week-preflight.json"
# Create only a new review directory, not a release branch or production pointer.
mkdir "$candidate"
cp -a "$scratch/result"/. "$candidate"/
printf '%s\n' "Review artifact ready: $candidate. Nothing deployed."
