# Reusable verified usage snapshot, not an automatic price update

**Research adapter only.** The current [review stack #111](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/111) still intentionally displays a dated, fixed Week 14 fixture. This adds a candidate approach to make a later complete weekly refresh a data-only update, without copying unconfirmed roster labels or silently mixing releases.

- The builder requires the [complete-week preflight](../overnight-week15-guard/README.md), exact verified player identity, matching season/cut and cumulative schedule counts, a named reviewed census revision, and game receipts that cannot contain a bye/future duplicate or invented scoring. It writes a **new** candidate directory only after verification. The incomplete Week 15 test correctly wrote nothing.
- A dated manifest and payload must match on season, week, stable exact revision, row count and SHA-256. File names are constructed from the verified integer season/week, not handed to fetch as an untrusted URI. The read-only test fixture validated all 617 Week 14 rows and rejected a different-week manifest, corrupt bytes, a duplicate identity and an out-of-scope player week even with a matching content digest.
- For players whose LOG scoring includes other units, label it “all actions.” Example: Travis Hunter can have offensive snaps in the usage column and defensive points in his LOG scoring column. Do not imply that those points came solely from the displayed offensive snaps.
- In a future app integration, update the display only after both artifacts verify. If the new fetch fails, retain the previously verified dated snapshot or show unavailable, not zero. Never connect this loader to valuation. There is no Week 15 live fixture in this branch.

Reproduce:
1. Run the independent complete-week preflight and build the closed-week census. Supply its committed CSV, receipt and exact repository SHA.
2. `python prepare_usage_snapshot.py <census.csv> <complete-preflight.json> <census-receipts.json> <new-output> --source-revision <git-sha> --as-of 2026-12-21T07:24:00Z`
3. `LOG_USAGE_FIXTURE_DIR=<new-output> node --test load_verified_usage.test.cjs`

The included Week 14 manifest example is the expected digest for that exact Week 14 source/cut, not permission to publish Week 15.
