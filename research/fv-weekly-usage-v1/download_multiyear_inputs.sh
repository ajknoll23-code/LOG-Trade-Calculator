#!/usr/bin/env bash
# Public data only. Does not write to calculator inputs or use credentials.
set -euo pipefail
root=${1:?Usage: download_multiyear_inputs.sh DEST [CURRENT_WEEK]}
current=${2:-14}
case "$current" in 4|5|6|7|8|9|10|11|12|13|14|15|16|17) ;; *) echo 'Invalid research-week cutoff' >&2; exit 2;; esac
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$root"/{unified,raw,injury,rosters}
base=https://github.com/nflverse/nflverse-data/releases/download
curl -fsSL --retry 2 https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv -o "$root/games.csv"
curl -fsSL --retry 2 "$base/players/players.csv" -o "$root/players.csv"
curl -fsSL --retry 2 https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv -o "$root/identity.csv"
curl -fsSL --retry 2 "$base/draft_picks/draft_picks.csv" -o "$root/draft.csv"
cp "$here/../player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json" "$root/scoring.json"
for y in $(seq 2013 2026); do
  curl -fsSL --retry 2 "$base/stats_player/stats_player_week_$y.csv" -o "$root/unified/stats-$y.csv"
  curl -fsSL --retry 2 "$base/snap_counts/snap_counts_$y.csv" -o "$root/snap-$y.csv"
  if [ "$y" -le 2023 ]; then
    curl -fsSL --retry 2 "$base/injuries/injuries_$y.csv" -o "$root/injury/$y.csv"
    curl -fsSL --retry 2 "$base/weekly_rosters/roster_weekly_$y.csv.gz" -o "$root/rosters/$y.csv.gz"
  fi
  n=17
  if [ "$y" -ge 2021 ]; then n=18; fi
  if [ "$y" -eq 2026 ]; then n="$current"; fi
  for w in $(seq 1 "$n"); do
    curl -fsSL --retry 2 "https://api.sleeper.com/stats/nfl/$y/$w?season_type=regular" |
      gzip -1 > "$root/raw/$y-$w.json.gz.tmp"
    mv "$root/raw/$y-$w.json.gz.tmp" "$root/raw/$y-$w.json.gz"
  done
done
