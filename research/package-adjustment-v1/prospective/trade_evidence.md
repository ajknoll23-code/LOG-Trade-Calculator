# Prospective Package-Trade Evidence

**Status: RESEARCH ONLY — no production consumer changed.**

- Captured evidence snapshots: `115`
- Current-league completed trades logged: `27`
- Numerically eligible trades: `10`
- Excluded trades: `17`

A trade is numerically eligible only when a stored evidence snapshot predates the Sleeper transaction timestamp. Current or post-trade values are never substituted.

## Exclusions

- `no_snapshot_captured_before_trade`: 15
- `one_or_more_assets_unresolved`: 2

## Pre-trade snapshot age

- Minimum hours: `1.53`
- Median hours: `18.16`
- Maximum hours: `25.81`

## Scope

- Includes player-only and pick-involving completed trades.
- Uses Fundamental Value only for package geometry.
- Market Value is captured as a separate evidence lens.
- Team Utility is not treated as the package-premium target.
- No lambda is fit here; Package Preference Voting remains the primary V1 calibration source.
