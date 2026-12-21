# Young-RB price premium: label cliff reproduced, no price change clears

**Research only.** This isolates the current RB age premium. It does **not** change the production multiplier, owner-approved quotes, roles, package math, picks, historical records, or live site. The football holdout never reads the 2026 quote board.

## What the current calculator does

The current app still adds a youth **age multiplier** bonus if all of the following are true: age <=25, raw production >=.65, and literal role is `Elite`. The continuous-DOB interpolator smooths birthdays, including the 23→24 anchor flattening. It does not smooth the role gate or raw .65 input boundary. This rule and the separate Elite production floor are different levers; this check isolates the former.

At synthetic age 22 the native Elite **age** multiplier rises from .851786 at raw .649999 to 1.390108 at .650001 (+63.2% for almost the same raw input); the equivalent Starter-tagged age multiplier barely moves. Two explicit label-free alternatives preserve the existing baseline age ramp/decline and multiply it by `1 + k × S((25−age)/4) × S((raw−.35)/.75)`, where `S(x)=3x²−2x³` after clamping `x` into [0,1]. Maximum increment `k` is .10 or .25. These are deliberate alternatives, not retrofitted to Jeanty's current quote.

## Historical results: model age, don't multiply price by a youth bonus

Official Sleeper scoring and PFR offense snaps were joined to the published NFL schedule through W14 in each origin and full completed outcome seasons. Source window 2018–25; four one-year holdouts (338 player seasons, 158 distinct players) and two completed two-year holdouts (165 player seasons, 111 distinct). Training origins must satisfy `origin + outcome_horizon < heldout_W14_origin`, so their complete outcome seasons are available before the next tested W14. Includes real low or zero following-season volume, and excludes unresolvable positive-snap score receipts or ambiguous current-team features. For target years before the move to 17 games, full totals are expressed on a 17-game scale.

Each forecast uses contemporaneous volume/usage (carries plus targets, snaps, availability), current/recent LOG points and prior-season context when it exists. The price-shape historical proxy uses an explicitly synthetic top-quintile W14 team-game production label and a declared raw proxy in place of unobserved archival hand labels/raw registry. A 75th/80th/85th threshold stress is recorded. These are not historical live-FV backtests. The learned alternatives are a ridge scoring forecast and logistic probability of at least 10 active offensive games with 150 carry/target opportunities, in **every** target season for the two-year outcome. Compare identical models without age, with simple smooth additive age, and with an extra smooth age-by-current-production interaction. Two-year scoring is year 1 plus .65 times year 2.

| Young, productive RBs (age <=25 and >=8 carry/target per team game at W14) | One-year MAE delta | Two-year MAE delta | Two-year cluster 95% interval |
|---|---:|---:|---:|
| Fixed smooth +10% vs same base age curve with no label bonus | −0.36 | −1.37 | −3.24 to +0.27 |
| Fixed smooth +25% vs same base age curve with no label bonus | −0.58 | −3.03 | −7.57 to +0.87 |
| Learned additive age vs no age | −2.89 | −8.45 | −15.89 to −1.17 |
| Learned smooth age+interaction vs no age | −3.15 | −9.58 | −17.61 to −1.87 |
| Extra interaction vs learned additive age | −0.26 | −1.12 | −2.11 to −0.25 |

MAE is absolute LOG points error, smaller is better. One-year subgroup has 74 observations/45 players; two-year has 37/27. Both fixed premium intervals also cross zero for one-year scoring. Additive age and the interaction both improved held-out durability vs the no-age logistic baseline (young productive pooled two-year Brier delta approximately −.036 for each), but the **extra interaction has no demonstrated durability lift** (−.0002; cluster interval −.0141 to +.0148). The newest synthetic Elite branch actually ranked some young RB outcomes better than either fixed smooth premium. No curve should be chosen merely for visual smoothness or that one holdout.

**Read:** continuous age is worth keeping as an input to modeled opportunity, longevity, and scoring. The largest improvement does not require a standalone price bonus; its incremental production interaction is small and doesn't show a durability improvement. Treat all effects as football prediction, not price calibration. No LOG exchange-rate holdout validates these dollar-scale FV changes.

## Exact native quote consequences today

Verified on public calculator `621384bc79e47c7fae27e2c8269ca8b3b54c2541`, with three independent roster hydration orders and an opening quote replay. 109 RB quotes: unpriced/floor inputs and every explicit owner price kept as-is (including Gibbs/Love). No change to non-RBs or the pick ladder. Opening and loaded prices agree for exact rows used by the test.

| Case | Age bonus deleted | Smooth 10% max | Smooth 25% max |
|---|---:|---:|---:|
| Ashton Jeanty, currently 7,035 / RB3 | 5,305 / RB7 | 5,560 / RB6 | 5,942 / RB5 |
| Bijan Robinson, currently 7,810 / RB2 | 7,541 / RB2 | 7,542 / RB2 | 7,545 / RB2 |
| De'Von Achane, currently 6,332 | unchanged | unchanged | unchanged |
| All changed quotes / strict RB pair reversals | 2 / 4 | 12 / 6 | 12 / 14 |
| Synthetic verdicts changed / package toggles | 85 / 12 | 152 / 21 | 259 / 47 |

Package figures are from 36,000 constructed, reproducible scenarios, not actual league offers. A wider smooth premium doesn't just affect Jeanty or Bijan: Judkins +399, Hampton +281 and Jadarian Price +211 in the larger synthetic variant. The modest variant still cuts Jeanty by 1,475. **Don't ship an automatic removal or a substitute cross-player uplift.** Freeze these existing points through the transition rather than "fix" their prices with a new curve lacking quote evidence. If staging a scoring shadow, start with the simpler additive-age training design and retain the latest completed outcome as a fresh check.

## Reproduce

- `python rb_age_holdout.py /path/to/public/source-cache /path/to/LOG/scoring_snapshot.json`. Cache: `games.csv`, `identity.csv`, PFR through nflverse `snap-YYYY.csv`, official Sleeper regular stats JSON compressed as `raw/YYYY-W.json.gz` for 2018–25. Scoring is `research/player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json` (same frozen league scoring across origin seasons). Source scoring is a hypothetical LOG scoring crosswalk to historical NFL results, not evidence that the league existed in 2018.
- `node rb_native_age_probe.cjs /path/to/pinned/main` uses actual native quote and pick functions in memory; it doesn't write HTML or activate features. Reproduce package figures using the existing research fixture runner with each native trial applied only to its exact changed IDs.
- [Full machine-readable receipt](receipt.json) includes fold metrics, player-cluster intervals, data coverage, quote deltas, and package effects.
