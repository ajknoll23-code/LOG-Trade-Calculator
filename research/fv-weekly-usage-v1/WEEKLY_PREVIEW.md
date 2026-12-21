# Read-only weekly quote preview

The preview joins an already verified research capture with a **read-only executable quote replay**. It retains all current quote rows, even for players without a reliable forecast. It never fills missing projections with zero or substitutes production points for FV.

For the archived Week 14 replay: 661 quotes retained; 575 forecasts admitted (529 exact same-position, 46 explicit fantasy eligibility); 86 withheld (29 no exact bridge, 28 no supported forecast, 26 kickers outside scope, two legacy quote shadows and one cross-position mismatch). The original 527-row forward comparison is untouched; the full preview is a separate engineering result. It does not grade future performance.

Forecasts rank within current verified LOG eligibility, only among matched players in that position. Roster labels are not a substitute for real on-field position. A live capture needs its archived checksum and explicit time zone; stale, future-dated, malformed or unsupported editions are rejected. Historical files always carry a replay label. The output is a local CSV, never a live trade calculator input.

The runnable steps, with the same reviewed local input sources:

    python weekly_preview.py PUBLIC_INPUTS VERIFIED_REPLAY_JSON FROZEN_QUOTES_JSON PUBLIC_PLAYERS_CACHE_JSON preview.csv

For a genuine timely research capture, also pass the recorded --capture-sha256. Save to a new path so an existing research receipt cannot be overwritten. See [RUN_MULTIWEEK.md](RUN_MULTIWEEK.md), [COVERAGE.md](COVERAGE.md) and [FV_RELEASE_PATH.md](FV_RELEASE_PATH.md).
