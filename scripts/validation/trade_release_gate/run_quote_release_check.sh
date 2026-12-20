#!/usr/bin/env bash
set -euo pipefail
base_ref=${1:?Supply a baseline git revision}
root="$(git rev-parse --show-toplevel)"
cd "$root"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
git archive "$base_ref" index.html data/league_rosters.json data/my_roster.json | tar -x -C "$scratch"
gate=scripts/validation/trade_release_gate
stamp="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
day="${stamp:0:10}"
clock_args=(--at "$stamp")
review_args=()
# Only a review file actually changed by this PR can grant an exception.
if [[ ${2:-} == pr ]]; then
  mapfile -t reviews < <(git diff --diff-filter=AM --name-only "$base_ref" HEAD -- "$gate/reviews" | grep -E '/[0-9]{4}-[0-9]{2}-[0-9]{2}\.json$' || :)
  if (( ${#reviews[@]} > 1 )); then
    echo "Only one dated quote review is allowed per pull request" >&2
    exit 1
  fi
  if (( ${#reviews[@]} == 1 )); then
    review="${reviews[0]}"
    day="$(basename "$review" .json)"
    review_args=(--review "$review")
    clock_args=() # Preserve existing date-pinned exception receipts.
  fi
fi
report="${QUOTE_RELEASE_REPORT:-/tmp/log-quote-release.json}"
status=0
node "$gate/check_quote_release.cjs" --base "$scratch" --candidate "$root" --as-of "$day" \
  --out "$report" "${clock_args[@]}" "${review_args[@]}" || status=$?
if [[ -f "$report" ]]; then
  node - "$report" <<'JS'
const fs=require('node:fs');
const r=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const lines=['### LOG quote release: '+r.status+' ('+(r.replayAt||r.asOf)+')','',
  '| Board | Before | After | FV changes | Review flags |',
  '|---|---:|---:|---:|---:|'];
for(const [name,b] of Object.entries(r.boards)){
  lines.push(`| ${name} | ${b.baseline} | ${b.candidate} | ${b.changed} | ${b.flags.length} |`);
}
lines.push('',r.trouble.length+' unresolved blockers; '+r.warnings.length+' roster/coverage notices.',
  'External benchmarks: '+r.market.status+'.',
  'Owner price pins: '+(r.ownerPolicy?.after??0)+' checked; '+(r.ownerPolicy?.flags?.length??0)+' ledger findings.',
  'Birthday inputs: '+(r.ageInput?.checked??0)+' exact matches checked; '+(r.ageInput?.flags?.length??0)+' review leads (advisory only).');
for(const flag of r.trouble) console.log(JSON.stringify(flag));
if(process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,lines.join('\n')+'\n');
console.log(lines.join('\n'));
JS
fi
exit "$status"
