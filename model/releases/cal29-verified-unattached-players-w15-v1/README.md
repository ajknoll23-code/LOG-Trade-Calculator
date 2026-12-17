# LOG Week 15: two verified post-release statuses

Minnesota waived Jauan Jennings November 30 and Atlanta released Tua
Tagovailoa November 28. At the December 17 evidence check both stable
players had no current team in the Sleeper player cache; the latest
observed NFL weekly roster record was CUT. That statement is dated, not
a prediction they will stay unsigned. A later verified NFL team in a
roster sync takes precedence over the FA fallback.

Jennings drops from 3,202 to 2,809. This retains two thirds of his old
production input and only updates the remaining third. The new tranche
uses a deliberately generous scenario for a recent release: 60% of the
better measured 2025/2026 production, two points otherwise, and a 10%
easier replacement benchmark. It still points lower. For context, in 74
observed veteran skill-position release episodes, seven showed an active
roster return within three weeks, and 34 had no confirming roster row.
The missing observations are not treated as proof of no return. The
60% scenario deliberately exceeds the bound where all unknowns are
modeled as active returns. This is an uncertainty check, not a forecast
of a specific player's next contract or career.

Tagovailoa's corrected status changes no pricing: the model move under
the same stress was under the 5% threshold. No global free-agent or injury
penalty, no edits to historic model evidence, and no price changes for
any other asset. Official transaction links and the scenario inputs
are in the manifest.

```sh
git show 56e03b6e2aa7c296c10ccca515ad1a2a17c3c95e:index.html >/tmp/cal29-base-index.html
node model/releases/cal29-verified-unattached-players-w15-v1/verify_unrostered_delta.cjs /tmp/cal29-base-index.html
```
