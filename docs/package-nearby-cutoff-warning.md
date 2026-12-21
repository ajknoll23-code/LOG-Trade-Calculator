# Nearby package cutoff warning

This draft changes **no player or pick value, package premium, adjustment formula, saved quote or trade verdict**. It only makes a documented discontinuity easier to see before relying on a verdict. For the legacy V4 fallback only, it also flags a package total outside the source-catalog band, allowing the generator's ±.035 tolerance. That label uses raw totals for context and never changes the result. The prior “Near a package cutoff” immediate ±1 diagnostic remains intact; this is a separate on-demand look up to 100 FV either side of each quoted player, changing one player at a time.

- Start with LOG's own engine and exact integer prices. For 1v2 and 1v3, inspect adjacent points on each one-player axis. Report the closest material jump, not the change from the current quote over a wide price move; no claim is made about simultaneous moves or about offers with no reported witness.
- The button is hidden on 1v1, mixed player/pick, unsupported positions, or if the underlying package feature is disabled. It never pairs picks with a fictitious premium. The check yields between each axis and drops a stale result rather than writing it back after the user edits the offer.
- Actual Jeanty example: viewed at Fields 1,510, the nearest witness is 1,478→1,479, which activates 7,395 FV of bonus for Jeanty. The raw package only gained one point. This is a warning, not a price change or a fairness assessment.
- Mobile/desktop Chromium 320/390/1280 test exercises real calculator UI; basket, storage, and verdict remain identical. It also exercises cancel-on-edit and unsupported control hiding. Exact native base quote replay on 565 static and 661 roster-loaded quotes shows zero changes across all entry/load sequences.
- While comparing deeper alternatives, [the research-only replay](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/114) retains the existing results and limits. This draft does not include any reprice or replace the current consolidation economics.

Unit: `node --test scripts/validation/trade_nearby_package_cutoff.test.cjs scripts/validation/trade_package_boundary.test.cjs`. Browser: `CHROMIUM_PATH=<chromium> node scripts/validation/trade_nearby_package_cutoff_browser.cjs <calculator-dir>`. Historical thresholds and holdouts stay in their original files.


## A different raw and adjusted verdict

If the existing model changes the verdict band or which side leads, the headline now says **Depends on package adjustment**. The raw verdict and the package estimate appear side by side instead of presenting the adjusted outcome as the only result. Offers where the models agree keep their original headline. All package amounts, cutoff rules, displayed player FV and quote state stay untouched.

The staged-price example verified at 320, 390 and 1280 px is Gibbs 9,497 against Young/Jefferson/Freiermuth 10,083: raw is Fair Trade; the old fallback estimates Strongly favors A. The old model still computes its bonus, but this readout does not promote it to the only answer. This is a presentation safeguard, not a new numerical package formula.
