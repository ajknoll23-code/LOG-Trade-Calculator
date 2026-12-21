# Trade Desk: observed usage, not a role grade

Draft UI only. The calculator now separates game participation and recorded LOG scoring from valuation. Player cards, position leaders, roster/needs rows and trade targets show, for example:

- Alex Anzalone: Full-time usage · 99% defensive snaps · 13 games. Separately: 9.9 LOG PPG.
- Bryce Young: Full-time usage · 97% offensive snaps · 13 games. Separately: 19.4 LOG PPG.
- Jeremiah Trotter Jr.: 66% defensive snaps · 9 games · 78% last 3 active games. Separately: 13.9 LOG PPG.

Each row carries a visible 2026 W14 stamp. Mean percentage is across recorded games with snaps on the relevant unit. “Full-time usage” is a historical, measured-workload cue from the census, not a projection, depth-chart guarantee or quality tier. Kickers use special-teams snaps only. No verified evidence is labeled unavailable, not zero. The data is separate from the Week 5 projected role-band study, which is not fetched or displayed in the main calculator.

The runtime joins against the exact quoted Sleeper ID and LOG position; the source matched both teams in all 208 completed games through W14. There are 617 verified player rows; three have an observed game but zero snaps on the relevant unit. No roster ownership, provider subscriber data, game-level stats, player names or raw quote data enter the display file. The saved quote's ID must match its current canonical identity. Multi-unit split / box score notes remain available separately.

No hits to price math, picks, package math, freshness checks or saved prices. The optional What-if role assumption is still available as a disclosure. Legacy “needs” outputs are labeled as based on old depth tags, not on observed usage.

Source: [full Week 14 snap audit](https://github.com/ajknoll23-code/LOG-Trade-Calculator/blob/7f58412ab629b725e863f7f96512e93b9f5894c1/research/fv-bulk-reprice-dec21/ROLE_SNAP_AUDIT_W14.md). Rebuild from its exact census artifact:

```sh
python scripts/build_trade_observed_usage_w14.py /path/to/ROLE_SNAP_CENSUS_W14.csv data/trade_observed_usage_2026_w14.json
node scripts/validation/role_band_inline_regression.js
node scripts/validation/trade_observed_usage_browser.cjs # Playwright plus CHROMIUM_PATH
```

## Proof

- Ran the public calculator entry point in Chromium at 320px, 390px, and 1280px, plus a failed-data case. Real player-add controls verified Anzalone/Bryce/Trotter and special teams; verified wrong-ID and unavailable receipts, custom What-if disclosure and edit preservation, and no horizontal overflow.
- Compared the actual browser quote boards and the native release replay against `621384bc`: **zero quote differences** among 565 static and 661 players in each of three hydrated orderings. Owner anchors and positions were unchanged. These tests do not grade a proposed price formula.
- The fixture is generated with decimal half-up encoding, exactly reproducible from the pinned review CSV. It is a single historical snapshot. Refreshing it to a new completed week requires an explicit new evidence/version record; partial Week 15 is not substituted automatically.

## Position Leaders now follows the verified quote identity

The pre-existing leaderboard showed Kevin Coleman twice after the roster loaded (1,676 historical shadow and 701 canonical) even though Add Player correctly picked the exact-ID 701 quote. Bam Knight appeared alongside Zonovan Knight too. The draft hides only the already-reviewed shadow aliases, and holds both names if the exact roster proof is unavailable or mismatched. It leaves the two stored historical quotes and all underlying arithmetic untouched. The real Team Research browser check covers both names and a forced wrong-ID hold at 320, 390 and 1280 px.
