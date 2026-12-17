# Midpoint continuous-age Fundamental Value release candidate

This candidate changes real canonical Fundamental Value, not the sensitivity label or projection scoring. It uses the already deployed age multipliers as adjacent interpolation anchors, centered at (k+.5) for old integer age bin (k). Player production, position weights, role multipliers, Package Adjustment, scoring, owner-approved exact anchors, kickers, and the existing RB path are unchanged.

## Trusted input and date

The new path is limited to 331 unambiguous already-modeled QB/WR/TE/DL/LB/DB players whose stable Sleeper ID and DOB match the roster and players-cache inputs. It uses the UTC pricing vintage `2026-12-17`, not the current clock. Position, role and age must match the canonical input, and a mismatching known Sleeper ID or DOB fails closed to legacy valuation. A lagging synced integer birthday does not switch the reviewed curve on/off. Manual edited or unknown-DOB scenarios continue the old calculation.

- Roster evidence Git blob: `de5b0416b1f5a2f444813cc0427259c6d9c51e5b`
- Players cache evidence Git blob: `d7500aa15c3b260f27596d534d24a79b7cf212f3`
- Prior production commit and rollback base: `b5585ecfcb597be04762cdc8185c21455b59a7f1`

Relative to old integer FV on the reviewed synced cohort: 156/331 reprice (88 up, 68 down); 2 move by at least 250 FV; maximum move 490 (Baun). Centering at the birthday instead of at the age-bin midpoint would move 19 by at least 250, maximum 1,017. These are observed price movements against replay inputs, not validation of trade-market accuracy.

| Player | Prior FV | Candidate FV |
|---|---:|---:|
| Zack Baun | 4,810 | 4,320 |
| Myles Garrett | 5,494 | 5,283 |
| Carson Schwesinger | 4,887 | 5,014 |
| Malik Nabers | 4,083 | 4,042 |
| Dak Prescott | 5,489 | 5,489 |

The largest next-birthday old move on the audited cohort was 1,246 FV and the candidate's largest next-birthday day-over-day move was 4 FV at fixed non-age inputs. Baun's own live integer 29→30 gap is 1,055, versus at most 4 day-over-day.

## Public consumers and each future vintage

Index, standalone free-agent board, and the Python snapshot/uncertainty path use the same dated non-RB valuation. Existing uncertainty methodology is unchanged; its generated output carries the new exact price vintage. The prospective capture preflight refuses a stale/mixed non-RB artifact before accepting new snapshots, and never edits historical captures. Market and FV+Votes retain their existing exact-price freshness gates; stale old companion prices will be omitted until their respective approved refreshes. No historical market or votes are rewritten.

To advance the vintage deliberately from a clean review branch with repo dependencies available:

```sh
python3 scripts/validation/advance_non_rb_age_vintage.py --as-of YYYY-MM-DD --write
```

Inspect before/after prices and confirm standard parity; then commit index, generated board, uncertainty JSON and report in **one** transaction. The operator tool changes only those four files and rolls back local files if any generation/check step fails. It does not push, execute a workflow, replace the evidence universe, change market/vote artifacts, or auto-advance daily. The familiar data refresh reads the explicitly released vintage. A future verified DOB map expansion is separate from a date advance.

## Verification and rollback

Run the focused candidate test with `TRADE_RESULT_BASELINE` pointing at a copy of the prior production index and `LOG_AGE_ROSTER` at the pinned roster fixture. Run existing repo regression and generated board parity. Perform browser/mobile smoke against the reviewed branch before merge and against the exact deployed SHA only after separate deployment approval.

Rollback: revert the eventual reviewed merge as one unit (not individual index/board/data edits), then verify the public index, board parity, and the previous vintage's uncertainty artifact together. Neither capture data nor frozen study files are part of this change.
