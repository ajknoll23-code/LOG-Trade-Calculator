# Three exact player confirmation guards

This narrow trade-entry change does not alter the valuation formula, player prices, pick prices, package rules, roster data, or market warnings. It reuses the already deployed confirmation path for literal duplicate names.

- Confirm Washington RB Devin Neal (Sleeper 12476), not the duplicate DB profile. [Washington's player record](https://www.commanders.com/team/players-roster/devin-neal/)
- Confirm Green Bay QB Cam Miller (12688), not the duplicate CB profile. [Green Bay's player record](https://www.packers.com/team/players-roster/cam-miller/)
- Confirm Cincinnati DL Myles Murphy (10875), not the duplicate DL profile without a current team. [Cincinnati's player record](https://www.bengals.com/team/players-roster/myles-murphy/)

All three quotes kept exactly their existing numeric values (798, 1,438 and 2,157 FV), after static, league-only, personal-first and league-first hydration. Test typing the exact name to see the confirmed team/position choice, then select that visible suggestion to add the one canonical asset. That explicit choice binds the exact Sleeper ID to the saved quote and rejects a conflicting live ID.
