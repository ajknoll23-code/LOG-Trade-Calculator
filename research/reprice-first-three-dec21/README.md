# Production candidate: first three player-value updates

**Draft, not deployed.** This is a narrow first release, not the 77-player shadow board. It uses completed Week 14 inputs, with Week 15 excluded until the full slate and snap feed are complete.

| Exact LOG player | Live | Candidate | Decision basis |
| --- | ---: | ---: | --- |
| Bryce Young | 3,946 | 4,259 | Current majority-snap and LOG production estimate improved; use the weakest of the frozen normal, trimmed and reduced-TD cases, then shrink by square root. |
| Malachi Fields | 1,004 | 1,355 | Verified production and matched market ordering place him above Burks. The earlier 1,510 test exceeds the existing 35% single-release cap. |
| Deion Burks | 1,676 | 1,325 | Retire the exact old depth carryforward using a sealed, measured-input review. Keep the two WRs at a combined 2,680. |

The Fields/Burks move is a **capped correction to their order**, not an independently fitted exchange price. Fields outscored Burks in 10 of 11 paired weeks through W14, and still leads after removing receiving TDs and the two largest favorable differences. Use the weaker of two reasonable projections, shrink their relative ratio, and limit the transfer by the existing release cap. This choice has separately pinned measurement receipts; the numerical coefficient is the mapping of the documented estimate into the current FV formula. No synthetic price proof or new owner pin is used. [All exact receipts and numerical decisions](CANDIDATE_REVIEW.json).

The first QB case improves direction, not blanket QB forecasting evidence. The newest archival QB scoring holdout did not validate a wider QB reprice. Keep Jefferson, Pittman and all other cases separate, and keep Trotter conditional on role persistence. The complete-W15 research check remains queued.

## Tests before publishing

- Exact current-calculator replay: **three** targeted moves at opening and in each of the three roster-load orders, 658 other loaded player quotes unchanged. Positions, pick quotes, dates of birth, owner pins, and package formula remain as they were.
- Verified the checked-in 35% cap and the same-day price review signatures at the real UTC time after the proof existed. The 48-member historical CAL22 cohort and 528 monotonicity probes remain unchanged. Any exact measured successor in that historical cohort must have an ID-bound sealed source receipt and pass the same probes; no early timestamp is fabricated.
- Native 320, 390 and 1280 px player search returned the correct three IDs and prices, then refreshed all three stale saved quotes together. Twenty-five local repository regression groups passed. Free Agent Board and current value-sensitivity artifacts were rebuilt; only three uncertainty rows differ against a regenerated current baseline. Market vote artifacts were not republished.
- In 36,000 synthetic offers, 174 displayed verdicts changed and package eligibility toggled 59 times. These are tests, not actual trade frequencies. In the known Jeanty scenario the new Fields quote **1,355** is below the exact 1,479 trigger, so no 7,395 bonus appears there. Other existing package cliffs remain. A Bucky Irving example loses 3,934 of old package premium when Burks moves by 351. The separate cutoff warning and package research remain independent drafts.

Do not merge the 77-player reprice or package branches with this price-only candidate. Review the three exact values and package caveat explicitly before activation.

Reproduce: run the dated quote release gate, targeted Python allowlist `STATIC_ALLOWLIST.json`, and `CHROMIUM_PATH=<chromium> node research/reprice-first-three-dec21/native_browser.cjs <calculator-dir>`. See [quote gate receipt format](../../scripts/validation/trade_release_gate/README.md).
