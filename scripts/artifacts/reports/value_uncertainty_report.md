# Trade Desk Value Uncertainty — Sensitivity Envelope V1

Method: `sensitivity-envelope-v1`  
Policy SHA256: `bafc53164f6d98448965c5d0b531b14be31a3d744f0e4a44d6cdac71b6c05247`

## Critical interpretation

**These ranges are not probability confidence intervals.** They are deterministic sensitivity envelopes around the deployed point value using currently observable projection disagreement, historical sampling noise, and availability-history signal.

- Players: **565**
- Width quartiles: Q25 **21.1%**, median **28.6%**, Q75 **41.1%**
- Provider coverage (0/1/2): **{'0': 36, '1': 41, '2': 488}**
- History coverage: **{'insufficient': 126, 'with_2plus_games': 439}**

## Position summary

| Pos | N | Median half-width | Median provider component | Median history component | Median availability component |
|---|---:|---:|---:|---:|---:|
| QB | 64 | 45.2% | 13.8% | 17.2% | 28.9% |
| RB | 97 | 29.1% | 16.1% | 18.5% | 4.3% |
| WR | 114 | 29.3% | 15.8% | 22.5% | 6.9% |
| TE | 44 | 25.2% | 9.6% | 19.2% | 7.1% |
| DL | 87 | 26.2% | 13.1% | 20.9% | 5.2% |
| LB | 78 | 24.9% | 18.9% | 14.6% | 2.6% |
| DB | 65 | 25.4% | 18.1% | 14.4% | 1.9% |
| K | 16 | 39.0% | 31.2% | 20.9% | 10.4% |

## Widest current envelopes

| Player | Pos | Center | Low | High | Half-width | Tier |
|---|---|---:|---:|---:|---:|---|
| adam randall | RB | 952 | 0 | 1904 | 100.0% | very_high |
| deshon elliott | DB | 2711 | 0 | 5422 | 100.0% | very_high |
| jameis winston | QB | 1086 | 0 | 2172 | 100.0% | very_high |
| tyrel dodson | LB | 4295 | 0 | 8590 | 100.0% | very_high |
| anthony richardson | QB | 879 | 9 | 1749 | 99.0% | very_high |
| malik nabers | WR | 4042 | 160 | 7924 | 96.0% | very_high |
| eli heidenreich | RB | 1077 | 46 | 2108 | 95.7% | very_high |
| dezhaun stribling | WR | 2337 | 184 | 4490 | 92.1% | very_high |
| jj mccarthy | QB | 854 | 74 | 1634 | 91.4% | very_high |
| brashard smith | RB | 739 | 70 | 1408 | 90.6% | very_high |
| tommy devito | QB | 1573 | 157 | 2989 | 90.0% | very_high |
| tanner mckee | QB | 1073 | 116 | 2030 | 89.2% | very_high |
| will johnson | DB | 2222 | 268 | 4176 | 87.9% | very_high |
| jordan james | RB | 824 | 107 | 1541 | 87.0% | very_high |
| nick bosa | DL | 3823 | 555 | 7091 | 85.5% | very_high |
| alec pierce | WR | 4405 | 689 | 8121 | 84.4% | very_high |
| jaylon carlies | DB | 1900 | 322 | 3478 | 83.0% | very_high |
| jake tonges | TE | 1108 | 199 | 2017 | 82.0% | very_high |
| jayden reed | WR | 3326 | 607 | 6045 | 81.7% | very_high |
| reggie virgil | WR | 864 | 168 | 1560 | 80.6% | very_high |

## V1 guardrails

- The center value is unchanged from the deployed calculator.
- KTC/internal market ratings are not used as fundamental uncertainty truth.
- Injury status is not converted into an unvalidated point-value penalty.
- Missing-source imputation comes from observed position-cohort dispersion.
- The envelope will only receive a probability label after out-of-sample calibration supports one.
- The exported ranges use projection disagreement without publishing individual provider projections.
