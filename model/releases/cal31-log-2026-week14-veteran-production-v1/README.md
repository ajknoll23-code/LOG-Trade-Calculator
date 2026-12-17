# LOG Week 14: two veteran production corrections

Refresh Chuba Hubbard 2,747 → 3,708 and Chris Godwin Jr. 2,798 → 1,910 with
the same targeted production method as CAL27 and CAL30. Changes are bounded
by raw magnitude and exact calculator quotes. No other player's value is
changed, and the pick scale, frozen work, owner approvals, market ballots
and availability rules are unchanged.

The Hubbard direction survived removal of his two strongest games and half
weight on non-passing touchdowns. It is not a replacement for longer-term
dynasty evidence, but shows the old preseason-based input lagged sustained
2026 scoring. In Godwin's case the recheck used 12 measured prior games,
not the Week 14 shoulder absence, and Tampa Bay subsequently reported him
as a full participant to begin Week 15 preparation.

Hockenson and Mayer remain unchanged. Current health/role evidence did not
warrant turning their short-horizon signals into automatic price increases.

The sensitivity display was recentered with its existing method; it is not a
confidence interval or alternate trade model. Published point estimates and
all unaffected identities were verified by the static allowlist and the exact
Trade Desk roster and saved-quote replays.

```sh
git show 0d378980fb148b92ef2f43f894699be243bc51c7:index.html >/tmp/cal31-base-index.html
node model/releases/cal31-log-2026-week14-veteran-production-v1/verify_quote_delta.cjs /tmp/cal31-base-index.html
```
