# Position Weight / Cross-Position Economics V2 — Phase 5 Prospective Evaluator

Method: `position-weight-v2-phase5-prospective-v1`  
Status: **`STABILITY_REVIEW_ELIGIBLE`**

## Guardrail

**Research only. No POSITION_WEIGHT deployment is authorized.**

- Frozen at: **2026-09-06T01:51:36.482597Z**
- Frozen prediction SHA256: `bfe708b0aa991a2cfbafbb008b60944349fc040134e4bcd67f8d3cf79691ca47`
- Completed consecutive weeks used: **[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]**
- Full structural-allocation universe: **549**
- Primary real-history cohort: **441**

## Frozen variants

| Variant | QB | RB | WR | TE | DL | LB | DB |
|---|---:|---:|---:|---:|---:|---:|---:|
| `deployed_control` | 1.300 | 0.890 | 1.000 | 0.820 | 0.930 | 1.120 | 0.870 |
| `bridge_50` | 1.757 | 1.222 | 1.000 | 0.753 | 0.813 | 1.095 | 0.765 |

## Primary prospective metric

**Cross-position pairwise ordering accuracy. Higher is better.**

Same-position pairs are excluded. A common global scale cannot change this metric.

| Variant | Players | Pairwise accuracy | Comparable cross-position pairs |
|---|---:|---:|---:|
| `deployed_control` | 428 | 0.7358 | 76752 |
| `bridge_50` | 428 | 0.7478 | 76752 |

Bridge-50 pairwise accuracy delta vs control: **+0.0120**

## Secondary normalized-error metric

| Variant | Min-max MAE | Min-max RMSE |
|---|---:|---:|
| `deployed_control` | 0.1536 | 0.1926 |
| `bridge_50` | 0.1103 | 0.1478 |

Bridge-50 normalized MAE delta vs control: **-0.0433**

## Weekly structural allocation audit

| Week | Usable | QB | RB | WR | TE | DL | LB | DB |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Yes | 24 | 34 | 26 | 12 | 29 | 42 | 25 |
| 2 | Yes | 24 | 33 | 27 | 12 | 30 | 40 | 26 |
| 3 | Yes | 24 | 30 | 30 | 12 | 26 | 46 | 24 |
| 4 | Yes | 24 | 32 | 28 | 12 | 33 | 37 | 26 |
| 5 | Yes | 24 | 28 | 32 | 12 | 27 | 40 | 29 |
| 6 | Yes | 23 | 29 | 32 | 12 | 29 | 37 | 30 |
| 7 | Yes | 22 | 38 | 24 | 12 | 27 | 38 | 31 |
| 8 | Yes | 20 | 30 | 34 | 12 | 31 | 39 | 26 |
| 9 | Yes | 23 | 34 | 27 | 12 | 29 | 43 | 24 |
| 10 | Yes | 23 | 29 | 32 | 12 | 29 | 42 | 25 |
| 11 | Yes | 24 | 29 | 31 | 12 | 32 | 40 | 24 |
| 12 | Yes | 21 | 32 | 31 | 12 | 36 | 36 | 24 |
| 13 | Yes | 21 | 32 | 31 | 12 | 34 | 35 | 27 |
| 14 | Yes | 22 | 31 | 31 | 12 | 31 | 35 | 30 |
| 15 | Yes | 22 | 33 | 29 | 12 | 30 | 38 | 28 |
| 16 | Yes | 22 | 34 | 28 | 12 | 31 | 34 | 31 |

## Readiness ladder

- Weeks 1–3: **collection only**
- Weeks 4–7: **early diagnostic only**
- Weeks 8–11: **calibration review eligible**
- Weeks 12–17: **stability review eligible**
- Week 18: **season-complete review**

## Interpretation

Higher cross-position pairwise accuracy is better. Weeks 1-3 are collection only and Weeks 4-7 are early diagnostics only. Do not promote bridge_50 before calibration-review readiness. A promotion case requires improvement versus deployed control in the aggregate, no persistent collapse in major position-pair diagnostics, acceptable normalized-error behavior, and reconciliation with the separately frozen Replacement Level, Production, Age, No-History, Opportunity, and Durability experiments.

## Fixed outside this experiment

- Production multipliers: frozen preseason
- Age: excluded from this positional-economics score
- Replacement Level V2: unchanged
- PM transform: unchanged
- Global value scale: irrelevant to the primary metric
- No-History/Rookie V2: unchanged
- Age Curve V2: unchanged
- Opportunity V2: unchanged
- Durability V2: unchanged
