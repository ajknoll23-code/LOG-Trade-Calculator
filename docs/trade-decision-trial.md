# LOG trade decision trial
This is not a new pricing formula. Open the staged Trade Calculator at
`index.html?trade-trial=1#build-trade`. On an ordinary visit the trial is hidden.
It adds no telemetry, rankings, trade submissions or changes to prices/verdicts.

## Run a real offer
1. Enter a real incoming, outgoing or counteroffer before it resolves. Use exact rostered players and real pick assets. Don't use synthetic offers as human results.
2. In the normal form, select the projection week and load Lineup Impact. The trial copies the verified summary at the moment it starts. No historical projections get recreated from later data. If the lineup data is unavailable, the decision view says so.
3. Start the trial and pick which side sends your assets. Each screen shows the offer and one view, in random order, without the other view visible. Rate accept/decline/counter/not enough information and whether the view helped. The contents make the views distinguishable, so this is an order-randomized comparison, not double-blind. The opt-in entry screen hides the verdict and asset FV badges so the old verdict is not visible before rating.
4. Download the ratings to keep them. No response is uploaded. If sharing ratings for analysis, use the private owner chat. Do not include trade-partner messages or identifying details in a public issue.

For the first eight consecutive real, distinct offers, count new-view-only helpful,
current-view-only helpful, both, and neither. Separate “would counter” from “not enough information.”
Keep building only if the decision view wins at least three more paired comparisons than it loses and
the evidence for its useful cases survives review. For repeats, use the first rating.
Eight cases are a product usefulness pilot, not evidence of statistical significance,
correct dynasty valuations, or what the other manager would have accepted.
No reviewers have been contacted and no human ratings have been collected.

## Evidence rules
- Match exact Sleeper ID, same league, completed before the trial, no more than 270 days old. In the historical audit, use each transaction's creation timestamp as cutoff. No subsequent grades or actual points enter the market comparison.
- Show up to three exact completed offers for each player, preserving bundles. Never infer the price of one asset from a bundle.
- A player-level observed round span requires at least two outright single-player, single-pick exchanges, all for the same next calendar year's draft, under the same LOG season and on distinct pick identifiers. It is an observed range, not a forecast or an automatically assigned counteroffer. No whole-package price range.
- In the published archive's 27 two-sided completed 2026 trades, one had any eligible earlier exact-player example, and zero had an eligible round range. This is a coverage audit, not a usefulness result. Do not fill that gap with chart prices. The external link goes to [FantasyCalc completed trades](https://fantasycalc.com/database); filters are listed, no third-party data is copied, and those offers cannot price LOG-specific IDP or mixed packages.
- Lineup Impact uses existing LOG lineup rules, active roster, verified available Sleeper projections and weekly scoring. Points are a weekly scenario, not a forecast of dynasty value. No game locks, pending waivers or automatic cuts; cut candidates require complete lineup and bench quotes. Missing data never becomes a zero-point difference.

## Local checks
From the repo checkout, use `python -m http.server 8080` for an interactive preview.
`node --test scripts/validation/trade_decision_trial.test.cjs scripts/validation/trade_lineup_impact.test.cjs`
checks data filters, actual archive timing, math, and rosters. The optional Playwright test
`node scripts/validation/trade_decision_trial_browser.cjs` checks the native app with
controlled Sleeper receipts at 320, 390 and 1280 px.
