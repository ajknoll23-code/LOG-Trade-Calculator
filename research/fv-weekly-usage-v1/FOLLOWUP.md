# Fair Value shadow: second-pass checks

This supplement keeps the core 527-player freeze intact. Nothing in this directory is a deployable LOG price feed. The later experiments are diagnostics on related historical seasons, not independent replication.

## Repeatable weekly capture

[`weekly_shadow_capture.py`](weekly_shadow_capture.py) applies the fixed 40%-new / 60%-prior forecast rule without writing quotes. It requires a complete schedule and matched stat/snap receipts. For a timely capture, it checks that the latest slate has finished, allows a four-hour data-settlement buffer from the last kickoff, and writes before the next slate. With a previous board, it requires the immediately prior week, same model version, digest match and a timely original capture. Missing or delayed data does not silently become zero production or an old/live forecast. Replay output cannot seed a timely capture.

On the actual archived Week 14 inputs, all 1,637 replayed forecasts matched the original exact-scoring shadow forecast within 0.000002 production points. The Week 15 live preflight correctly declined to write while official finals were missing. This is not an enabled workflow, a backdated capture or a deployment.

## Why a better forecast still isn't an automatic trade price

- **Archived market review:** 28 of 51 previously flagged offensive IDs still had sizable same-direction rank gaps under every production stress, including Purdy and Golden. Eleven showed smaller or thinner agreement, nine were mixed, two had opposite production evidence, and one had no exact shadow match. This is a **review list**, not 28 confirmed bad prices. Same-direction checks have correlated inputs. Bridge QB or young thin-sample risk still matters, particularly in cases like Cousins or a recent fill-in.
- **Real calculator mechanics:** In 36,000 synthetic trades (12,000 each one-for-one, one-for-two and one-for-three), the strict capped hypothetical shifted the verdict in **6,877** cases, while the uncapped transform shifted **15,515**. Even strict caps switched the package adjustment on/off in **2,177 / 24,000** multi-player scenarios. The terms and selection are fixed in the runner. These are not completed LOG trades or estimates of real-world frequencies, and the synthetic test does not tell us which verdict is better. It establishes that a price-release gate has to replay package verdicts, not just quote-size caps.
- **Identity sanity:** One legacy audit row and one live alias share Sleeper ID 13338. The real Add Player entry point blocks the unverified state and resolves both spellings to one 701-FV asset after verified roster hydration, in all three load orders. It refuses to add the same player on the other side. No duplicate live asset or new pricing bug found here. The ambiguous raw rows were excluded from the synthetic sample.

## More evidence about what to model

- **Win-now and dynasty are different targets.** A scoring-appearance model ranked the next three calendar weeks at .750 versus .708 for the two-year model. The two-year model ranked two future years at .743 versus .706 from the short-horizon model. Their top 12 lists differed by about 3.5 players per position/checkpoint. A bye or no scoring was included as observed absence in a complete week. Keep lineup impact / contender context separate from the dynasty quote.
- **Longer isn’t necessarily better.** A four-year direct and a four-year two-stage model did not generally beat the original two-year model at ranking four-year point totals; only QB/WR had small two-stage rank benefits. Just three mature origin cohorts overlap in their outcome years, so this doesn't establish much certainty about years 3–4.
- **Floor sensitivity:** The raw NFL ex-post matching floor is not the value of a real available player. Review of actual LOG starters (2024–26 Weeks 7–14) verified thousands of starts and rescored them under uniform 2026 LOG weights. League rules changed: 2026 has 17 rather than 15 starting slots, with additional RB and LB slots. In 2026, the median weekly bottom-third actual starter scored 13.46 at QB, 9.70 at LB, 7.15 at DB and 5.42 at DL. Those are played starter benchmarks, not free-agent availability or position premiums. The outcome lens based on NFL ex-post starter cutoffs did not improve on the simpler points model when specifically fit to that lens; it must not set cross-position trade rates.
- **Risk differs by tier.** A nominal 80% production interval calibrated on earlier mature origins covered only ~63% of predicted top-quartile RBs with one position-wide error band. Calibrating separately by predicted rank band improved that to about 79% but produced substantially wider intervals. Never show an exact FV or tight uncertainty band merely because an overall model scored well.
- **Complexity check:** Constrained trees did not improve the broad model; the linear two-stage model won six of seven position averages. Draft slot fading after the first three NFL years was directionally useful for low-prior RB and DL in five of six exploratory origins, including the latest two. They are a future sealed-cohort test, not a blanket draft premium.

## Re-run probes

Inputs use the same public files and exact scored features as [RUN_MULTIWEEK.md](RUN_MULTIWEEK.md). For the synthetic examples use a clean public checkout `REPO` at the initial audited main SHA, and the exact quote export from the core reproducibility instructions. Neither the raw simulated quote table nor private matchup receipts are published.

```bash
python weekly_shadow_capture.py INP INP/raw --mode live --week 15 --preflight-only
python weekly_shadow_capture.py INP INP/raw --mode replay --week 14 --out replay-w14.json
python verdict_stress.py multiyear-board.csv frozen-quotes.json /tmp/synthetic-quote-inputs.json
node verdict_stress.cjs REPO /tmp/synthetic-quote-inputs.json
node release_probe.cjs REPO
python -m unittest -v test_backtest.py test_multi.py test_weekly_shadow.py
```

Market triage reads the repo's own archived categorical [gap casebook](../trade-market-gap-casebook-dec21/) and [tier review](../trade-top-tier-gaps-dec21/), not proprietary vendor prices. For the aggregate starter check, point `actual_start_floor.py` to a private workspace containing authorized Sleeper league/matchup receipts. Its public report contains only aggregate rows and checksums, no fantasy roster membership.

### Additional robustness results

The [diagnostic summary](followup-summary.json) includes pair ordering, input-decay ablations, non-linear and four-season alternatives, and short-term/long-term target separation. It also includes a stress in which each held-out player ID is excluded from training on top of the chronological label embargo. That is a generalization stress, not evidence that the original uses future information about the same player.

Ordering just two rows as a trade pair is more intuitive than correlation. Among the prior model's top 24 at each position, the two-stage variation improved held-out pair ordering for QB (72.94% → 73.59%) and DL (63.73% → 64.13%). It worsened RB (68.74% → 66.57%). These are overlapping pairs from the same players and weeks, not unique trades. The reweight-by-recency and snap-reliability check only shifted position-level rank results by a few thousandths and is not a new primary model.

### Staged price changes still need checks

A narrower test puts a 2% / 150-point cap on the already guarded hypothetical changes. Across all inputs it changed 2,283 of 30,640 **touched** test offers (36,000 total). Restricting it to the 28 directional review leads changed 257 of 4,563 touched offers. Restricting it further to one robust QB case changed seven of 148 touched offers, including two package adjustment switches. Those are synthetic choices and scenario labels, not actual accepted trade prices or approval to reprice even one player. The tested safeguards should include both absolute quote changes and package behavior, and report results on trades affected rather than on a diluted sample alone.

The dated Week 13→14 replay carried smoothing over for 1,624 records and seeded 13 new/unmatched records. Its maximum measured numerical deviation from the specified blend after rounding was 0.000000600 point. A separate live form check confirmed that typing Kevin Coleman resolves to Kevin Coleman Jr. at 701, a second entry of the same player is rejected, and the active app still quotes Purdy at 4,902 and Golden at 3,111. None were edited.
