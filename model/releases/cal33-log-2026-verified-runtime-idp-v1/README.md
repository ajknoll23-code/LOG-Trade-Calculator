# CAL33 · Two roster-verified IDP value candidates

Draft only; no production deployment authorized. These players have measured production inputs and are searchable when the league roster has loaded, but do not belong to the static canonical board. The release does not promote them to static entries, change positional eligibility, or touch any other unpriced name.

| Player | Current roster-loaded FV | Candidate | Basis |
| --- | ---: | ---: | --- |
| Trenton Simpson | 1,523 | 1,714 | 12.31 verified LOG points across 13 active games; persistent off-ball workload. Baltimore counted 60 of 78 defensive snaps in Week 14. |
| Carl Granderson | 1,918 | 2,082 | 12.35 verified LOG points across 12 active games, and the direction persisted when heavily discounting sacks, turnovers and QB hits. Last week's hip status warrants a pre-merge role recheck; he was a full participant on Wednesday. |

Existing role, age and ranking inputs are left alone. The update takes only one-third of the distance to a stressed replacement-based production estimate. The stress takes out each player's two highest-scoring games, adds up to four 2025 game-equivalents, moves replacement 10% against the increase and cuts major-play credit. The largest raw change is capped at 12.5%. Debating an alternate defensive scoring setting is not a reason to copy another site's prices.

Exact identity is confirmed on the current public Sleeper player cache and roster response. Verify:
 
    python3 scripts/validation/trade_release_gate/check_targeted_runtime_fv_delta.py --base-html base-index.html --candidate-html index.html --manifest model/releases/cal33-log-2026-verified-runtime-idp-v1/release.json --players-cache data/players_cache.json --league-rosters data/league_rosters.json
    node model/releases/cal33-log-2026-verified-runtime-idp-v1/verify_runtime_quotes.cjs base-index.html

The first check keeps all 565 canonical static quotes, owner anchors, pick policy and unlisted production inputs exactly unchanged. The second runs seven roster-load paths; checked saved quotes do not silently change. The public free-agent board is only the required deterministic canonical multiplier mirror. No other output or frozen study is changed.

Keep this draft separate from CAL32 so it can be approved or held independently. If both drafts are accepted, re-run each validator against the refreshed combined base rather than forcing a conflict resolution.
