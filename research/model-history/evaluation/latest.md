# Trade Desk Historical Fundamental Backtest

Protocol: `fundamental-v1`  
Protocol SHA256: `b6e66793b947e629d8ea238663fc4ab9e94dc7fb6c6b52495ac1207451ba0b29`

## Status

- Snapshots seen: **59**
- Prediction states after deduplication: **40**
- Deduplicated repeated snapshots: **19**
- Outcome identity coverage: **100.0%**
- Completed realized weeks available: **[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]**
- Evaluated snapshot/horizon combinations: **59**
- Pending snapshot/horizon combinations: **46**

## Frozen V1 leakage rules

The scoring period containing a snapshot is excluded. Fixed 4-week and 8-week horizons are not graded until every required future week is complete. A week is only treated as complete when the realized-outcome refresh timestamp is on/after its Tuesday completion boundary derived from Sleeper's season start date.

## Evaluated horizons

| Snapshot | First future week | Horizon | Value↔total Spearman | Pairwise acc. | ProdMult↔active PPG Spearman | Active players |
|---|---:|---|---:|---:|---:|---:|
| 2026-09-01T21:10:40.561467Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-01T21:10:40.561467Z | 1 | future_8w | 0.641 | 0.734 | 0.527 | 519 |
| 2026-09-02T19:29:31.487917Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-02T19:29:31.487917Z | 1 | future_8w | 0.640 | 0.734 | 0.527 | 519 |
| 2026-09-03T04:38:42.789796Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-03T04:38:42.789796Z | 1 | future_8w | 0.640 | 0.734 | 0.527 | 519 |
| 2026-09-04T18:00:29.214394Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-04T18:00:29.214394Z | 1 | future_8w | 0.640 | 0.734 | 0.527 | 519 |
| 2026-09-05T19:46:05.101299Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-05T19:46:05.101299Z | 1 | future_8w | 0.641 | 0.734 | 0.527 | 519 |
| 2026-09-07T08:13:19.532310Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-07T08:13:19.532310Z | 1 | future_8w | 0.641 | 0.734 | 0.527 | 519 |
| 2026-09-08T18:25:19.343501Z | 1 | future_4w | 0.652 | 0.741 | 0.521 | 492 |
| 2026-09-08T18:25:19.343501Z | 1 | future_8w | 0.641 | 0.734 | 0.527 | 519 |
| 2026-09-09T04:34:48.848129Z | 2 | future_4w | 0.618 | 0.729 | 0.512 | 487 |
| 2026-09-09T04:34:48.848129Z | 2 | future_8w | 0.622 | 0.725 | 0.508 | 522 |
| 2026-09-11T18:07:00.902784Z | 2 | future_4w | 0.618 | 0.729 | 0.512 | 487 |
| 2026-09-11T18:07:00.902784Z | 2 | future_8w | 0.622 | 0.725 | 0.508 | 522 |
| 2026-09-13T23:50:54.635067Z | 2 | future_4w | 0.618 | 0.728 | 0.512 | 487 |
| 2026-09-13T23:50:54.635067Z | 2 | future_8w | 0.622 | 0.725 | 0.508 | 522 |
| 2026-09-15T18:48:59.471100Z | 2 | future_4w | 0.618 | 0.728 | 0.512 | 487 |
| 2026-09-15T18:48:59.471100Z | 2 | future_8w | 0.622 | 0.725 | 0.508 | 522 |
| 2026-09-18T18:01:40.209941Z | 3 | future_4w | 0.581 | 0.715 | 0.462 | 481 |
| 2026-09-18T18:01:40.209941Z | 3 | future_8w | 0.589 | 0.713 | 0.490 | 518 |
| 2026-09-18T21:46:15.738077Z | 3 | future_4w | 0.581 | 0.715 | 0.461 | 481 |
| 2026-09-18T21:46:15.738077Z | 3 | future_8w | 0.589 | 0.713 | 0.490 | 518 |
| 2026-09-22T18:39:49.573622Z | 3 | future_4w | 0.581 | 0.715 | 0.461 | 481 |
| 2026-09-22T18:39:49.573622Z | 3 | future_8w | 0.589 | 0.713 | 0.490 | 518 |
| 2026-09-23T14:31:27.159257Z | 4 | future_4w | 0.542 | 0.701 | 0.439 | 485 |
| 2026-09-23T14:31:27.159257Z | 4 | future_8w | 0.571 | 0.707 | 0.490 | 514 |
| 2026-09-25T19:05:53.729491Z | 4 | future_4w | 0.542 | 0.701 | 0.439 | 485 |
| 2026-09-25T19:05:53.729491Z | 4 | future_8w | 0.571 | 0.707 | 0.490 | 514 |
| 2026-09-28T19:50:00.062475Z | 4 | future_4w | 0.542 | 0.701 | 0.439 | 485 |
| 2026-09-28T19:50:00.062475Z | 4 | future_8w | 0.570 | 0.706 | 0.490 | 514 |
| 2026-09-29T19:53:44.405453Z | 4 | future_4w | 0.542 | 0.701 | 0.439 | 485 |
| 2026-09-29T19:53:44.405453Z | 4 | future_8w | 0.570 | 0.706 | 0.490 | 514 |
| 2026-10-03T15:42:38.355442Z | 5 | future_4w | 0.516 | 0.689 | 0.439 | 485 |
| 2026-10-03T15:42:38.355442Z | 5 | future_8w | 0.551 | 0.698 | 0.467 | 514 |
| 2026-10-06T20:06:49.786634Z | 5 | future_4w | 0.516 | 0.689 | 0.439 | 485 |
| 2026-10-06T20:06:49.786634Z | 5 | future_8w | 0.551 | 0.698 | 0.467 | 514 |
| 2026-10-07T19:34:40.907471Z | 6 | future_4w | 0.509 | 0.685 | 0.419 | 486 |
| 2026-10-07T19:34:40.907471Z | 6 | future_8w | 0.536 | 0.693 | 0.430 | 512 |
| 2026-10-09T19:58:24.408739Z | 6 | future_4w | 0.509 | 0.685 | 0.419 | 486 |
| 2026-10-09T19:58:24.408739Z | 6 | future_8w | 0.536 | 0.693 | 0.430 | 512 |
| 2026-10-13T20:42:14.868088Z | 6 | future_4w | 0.509 | 0.685 | 0.419 | 486 |
| 2026-10-13T20:42:14.868088Z | 6 | future_8w | 0.536 | 0.693 | 0.430 | 512 |
| 2026-10-16T18:35:02.577990Z | 7 | future_4w | 0.497 | 0.683 | 0.421 | 480 |
| 2026-10-16T18:35:02.577990Z | 7 | future_8w | 0.531 | 0.692 | 0.443 | 511 |
| 2026-10-20T19:05:47.647359Z | 7 | future_4w | 0.515 | 0.689 | 0.438 | 480 |
| 2026-10-20T19:05:47.647359Z | 7 | future_8w | 0.545 | 0.698 | 0.460 | 511 |
| 2026-10-28T13:35:13.959756Z | 9 | future_4w | 0.498 | 0.683 | 0.434 | 478 |
| 2026-10-28T13:35:13.959756Z | 9 | future_8w | 0.511 | 0.686 | 0.463 | 511 |
| 2026-11-08T12:03:52.838780Z | 10 | future_4w | 0.458 | 0.668 | 0.398 | 478 |
| 2026-11-10T21:15:10.418308Z | 10 | future_4w | 0.458 | 0.668 | 0.398 | 478 |
| 2026-11-13T21:08:46.329353Z | 11 | future_4w | 0.457 | 0.668 | 0.407 | 477 |
| 2026-11-17T22:51:50.869484Z | 11 | future_4w | 0.457 | 0.668 | 0.407 | 477 |
| 2026-11-20T22:06:04.711999Z | 12 | future_4w | 0.441 | 0.661 | 0.386 | 482 |
| 2026-11-24T23:49:34.639872Z | 12 | future_4w | 0.440 | 0.661 | 0.386 | 482 |
| 2026-11-27T23:10:03.640138Z | 13 | future_4w | 0.427 | 0.656 | 0.405 | 475 |

## Interpretation guardrails

- `value_vs_total_points` is the roster-value/availability target.
- `prod_mult_vs_active_ppg` is the cleaner production-rate target.
- KTC is **not** treated as fundamental truth here; future market calibration is a separate target.
- This evaluator reports evidence. It does not automatically rewrite player values or model constants.
