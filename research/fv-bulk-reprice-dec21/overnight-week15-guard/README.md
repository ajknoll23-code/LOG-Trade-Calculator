# Week 15 completeness guard

The Week 14 desk review and the upcoming Week 15 comparison stay separate. This finite check requires the **entire** known slate and official scores plus scoring and PFR participation coverage on both teams of every scheduled game. A missing game cannot disappear silently from a rolling source, and contrasting completed results do not produce an uneven whole-board reprice. Current PFR threshold is a fixture/club-game completeness guard; exact player receipts are still checked by the downstream input builder.

[First Week 15 check](WEEK15_PARTIAL_PREFLIGHT_DEC21.json): 15 of 16 finals at capture, NE–KC pending and 24 completed club-games still missing PFR coverage in the downloaded file. W14 passed as a positive control; incomplete W15 correctly refused with exit 4. Official isolated results (Bryce 32.70 LOG, Trotter 22.25, Anzalone 13.50) are relevant context but kept out of Week 14 training and not whole-week reprices. No Emmett Week 15 outcome was assumed.

Use with fresh public inputs: `python scheduled_week_preflight.py <nflverse-games.csv> <Sleeper-raw-week.json> <PFR-snap-counts.csv> <LOG-scoring.json> <receipt.json> --require-complete`. On success rerun the complete Week 15 role and quote draft against the frozen Week 14 comparison. On missing coverage, leave the W14 draft unchanged. No routine scheduling or production action is embedded here.

## Rebuild the review artifact without touching quotes

`bash run_closed_week_usage_review.sh <pinned-621384b-checkout> <downloaded-public-inputs> <new-output> 15 16 <UTC-as-of> <checked-out-reviewed-research-sha>` stops before creating the candidate if the whole-week check fails. The source directory is the ordinary download layout (`games.csv`, `identity.csv`, `snap-2025.csv`, `snap-2026.csv`, `scoring.json` and archived Sleeper raw files). The research checkout must be clean at the passed revision. The command reads the same December 21 quote epoch as the W14 baseline and holds a source identity if independent evidence now conflicts. It writes a dated usage-only candidate and an independent football-input bundle for review. It does not edit formula inputs, merge, or deploy.

Positive control: the parameterized audit reproduces W14 census CSV and JSON byte-for-byte. Negative control: attempted W15 audit with the captured incomplete-week receipt rejects before writing either file. This does not claim a finished W15 forecast or W15 price decision.
