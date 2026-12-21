#!/usr/bin/env bash
# Download upstream public inputs; archived checksums are in receipt.json.
set -euo pipefail
root=${1:?Usage: download_sources.sh DEST [LAST_SEASON]}
last=${2:-2026}
mkdir -p "$root/unified"
curl -fSL --retry 2 https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv -o "$root/games.csv"
base=https://github.com/nflverse/nflverse-data/releases/download
curl -fSL --retry 2 "$base/players/players.csv" -o "$root/players.csv"
for ((y=2015; y<=last; y++)); do
  curl -fSL --retry 2 "$base/stats_player/stats_player_week_$y.csv" -o "$root/unified/stats-$y.csv"
  curl -fSL --retry 2 "$base/snap_counts/snap_counts_$y.csv" -o "$root/snap-$y.csv"
done
