# Trade Desk Historical Market Backtest

Protocol: `market-v1`  
Protocol SHA256: `fe6ccf0d5b05bf15038e9239f4c7b18c1d8a40ba93f4f9db8cb01fcec6b0769a`

## Status

- Full snapshots seen: **46**
- Weekly market states after deduplication: **16**
- Same-week snapshots deduplicated: **30**
- Evaluated origin/horizon pairs: **38**
- Pending origin/horizon pairs: **10**

## What this measures

This is a **market-target** backtest, not a fundamental player-quality backtest. The current league market is the required persistence baseline. Trade Desk only adds market-predictive value when it beats that baseline on the same players.

## Evaluated horizons

| Origin | Future | Horizon | N | TD→future Spearman | Current market→future | Incremental Δ | Gap→change Spearman | Directional acc. |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 2026-W36 | 2026-W37 | 1w | 453 | 0.382 | 0.955 | -0.573 | 0.173 | 0.560 |
| 2026-W36 | 2026-W38 | 2w | 453 | 0.387 | 0.934 | -0.547 | 0.196 | 0.566 |
| 2026-W36 | 2026-W40 | 4w | 453 | 0.387 | 0.934 | -0.547 | 0.196 | 0.566 |
| 2026-W37 | 2026-W38 | 1w | 476 | 0.381 | 0.979 | -0.599 | 0.091 | 0.540 |
| 2026-W37 | 2026-W39 | 2w | 476 | 0.381 | 0.979 | -0.599 | 0.091 | 0.540 |
| 2026-W37 | 2026-W41 | 4w | 476 | 0.381 | 0.979 | -0.599 | 0.091 | 0.540 |
| 2026-W38 | 2026-W39 | 1w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W38 | 2026-W40 | 2w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W38 | 2026-W42 | 4w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W39 | 2026-W40 | 1w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W39 | 2026-W41 | 2w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W39 | 2026-W43 | 4w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W40 | 2026-W41 | 1w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W40 | 2026-W42 | 2w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W40 | 2026-W44 | 4w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W41 | 2026-W42 | 1w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W41 | 2026-W43 | 2w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W41 | 2026-W45 | 4w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W42 | 2026-W43 | 1w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W42 | 2026-W44 | 2w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W42 | 2026-W46 | 4w | 483 | 0.380 | 1.000 | -0.620 | — | — |
| 2026-W43 | 2026-W44 | 1w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W43 | 2026-W45 | 2w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W43 | 2026-W47 | 4w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W44 | 2026-W45 | 1w | 483 | 0.385 | 1.000 | -0.615 | — | — |
| 2026-W44 | 2026-W46 | 2w | 483 | 0.385 | 1.000 | -0.615 | — | — |
| 2026-W44 | 2026-W48 | 4w | 483 | 0.385 | 1.000 | -0.615 | — | — |
| 2026-W45 | 2026-W46 | 1w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W45 | 2026-W47 | 2w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W45 | 2026-W49 | 4w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W46 | 2026-W47 | 1w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W46 | 2026-W48 | 2w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W47 | 2026-W48 | 1w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W47 | 2026-W49 | 2w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W48 | 2026-W49 | 1w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W48 | 2026-W52 | 4w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W49 | 2026-W53 | 4w | 483 | 0.384 | 1.000 | -0.616 | — | — |
| 2026-W52 | 2026-W53 | 1w | 483 | 0.401 | 1.000 | -0.599 | — | — |

## Interpretation guardrails

- Negative incremental delta means current-market persistence beat Trade Desk for that horizon.
- Positive gap→change relationship means model/market disagreement anticipated later market movement.
- Voter concentration is preserved per evaluated pair; concentrated voting makes apparent movement less independent.
- This report never rewrites player values, position weights, or Team Utility automatically.
