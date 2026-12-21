# Trade Desk Value Uncertainty — Sensitivity Envelope V1

Method: `sensitivity-envelope-v1`  
Policy SHA256: `bafc53164f6d98448965c5d0b531b14be31a3d744f0e4a44d6cdac71b6c05247`

## Critical interpretation

**These ranges are not probability confidence intervals.** They are deterministic sensitivity envelopes around the deployed point value using currently observable projection disagreement, historical sampling noise, and availability-history signal.

- Players: **565**
- Width quartiles: Q25 **20.9%**, median **28.3%**, Q75 **39.6%**
- Provider coverage (0/1/2): **{'0': 37, '1': 43, '2': 485}**
- History coverage: **{'insufficient': 126, 'with_2plus_games': 439}**

## Position summary

| Pos | N | Median half-width | Median provider component | Median history component | Median availability component |
|---|---:|---:|---:|---:|---:|
| QB | 64 | 44.7% | 12.0% | 17.2% | 28.9% |
| RB | 97 | 28.3% | 15.7% | 18.5% | 4.3% |
| WR | 114 | 29.4% | 14.9% | 22.5% | 6.9% |
| TE | 44 | 24.9% | 9.6% | 19.2% | 7.1% |
| DL | 87 | 26.4% | 12.3% | 20.9% | 5.2% |
| LB | 78 | 24.3% | 18.1% | 14.6% | 2.6% |
| DB | 65 | 25.2% | 18.4% | 14.4% | 1.9% |
| K | 16 | 38.3% | 30.4% | 20.9% | 10.4% |

## Widest current envelopes

| Player | Pos | Center | Low | High | Half-width | Tier |
|---|---|---:|---:|---:|---:|---|
| deshon elliott | DB | 2711 | 0 | 5422 | 100.0% | very_high |
| jameis winston | QB | 1086 | 0 | 2172 | 100.0% | very_high |
| tyrel dodson | LB | 4295 | 0 | 8590 | 100.0% | very_high |
| anthony richardson | QB | 879 | 14 | 1744 | 98.4% | very_high |
| adam randall | RB | 947 | 17 | 1877 | 98.2% | very_high |
| malik nabers | WR | 4042 | 160 | 7924 | 96.1% | very_high |
| eli heidenreich | RB | 1077 | 61 | 2093 | 94.4% | very_high |
| jj mccarthy | QB | 854 | 52 | 1656 | 94.0% | very_high |
| tommy devito | QB | 1573 | 109 | 3037 | 93.1% | very_high |
| brashard smith | RB | 739 | 70 | 1408 | 90.6% | very_high |
| dezhaun stribling | WR | 2337 | 244 | 4430 | 89.5% | very_high |
| will johnson | DB | 2222 | 268 | 4176 | 87.9% | very_high |
| jordan james | RB | 819 | 106 | 1532 | 87.0% | very_high |
| nick bosa | DL | 3823 | 552 | 7094 | 85.6% | very_high |
| alec pierce | WR | 4405 | 689 | 8121 | 84.4% | very_high |
| jalen mcmillan | WR | 2452 | 424 | 4480 | 82.7% | very_high |
| jake tonges | TE | 1108 | 199 | 2017 | 82.0% | very_high |
| jayden reed | WR | 3326 | 607 | 6045 | 81.7% | very_high |
| jaxson dart | QB | 5091 | 990 | 9192 | 80.6% | very_high |
| reggie virgil | WR | 864 | 173 | 1555 | 80.0% | very_high |

## V1 guardrails

- The center value is unchanged from the deployed calculator.
- KTC/internal market ratings are not used as fundamental uncertainty truth.
- Injury status is not converted into an unvalidated point-value penalty.
- Missing-source imputation comes from observed position-cohort dispersion.
- The envelope will only receive a probability label after out-of-sample calibration supports one.
- The exported ranges use projection disagreement without publishing individual provider projections.
