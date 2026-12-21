# LOG League Tools
The public home now opens Trade Comps. Lineup Impact is a separate tab that models a player swap from active LOG rosters and current weekly projections. The result shows starter changes, comparable projected points when available, and required cut counts. It never submits a trade or changes a roster. A pick or FAAB is not needed in the form because it does not fill an active roster spot or add weekly points.

GitHub Pages builds `log-tools.html` as `/index.html` using its Jekyll permalink. The old source `index.html` is excluded from Pages, as is the trial bundle. Keeping it in the repository preserves historical reproduction, frozen studies and shared generated inputs without publishing the calculator entry point. No data or existing archive was removed. The separate Player Finder deployment is untouched. Old build redirects to Trade Comps; saved Trade Comps links still work. No automatic work on retired pricing is implied by keeping the source.

Run the isolated UI check with Playwright and Chromium:
`node scripts/validation/log_league_tools_browser.cjs`.
