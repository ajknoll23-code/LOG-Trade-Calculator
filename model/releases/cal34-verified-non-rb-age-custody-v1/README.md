# CAL34 · Five verified age-input corrections

Draft for review only. A separate exact-ID audit found five priority cases where current calendar age and the calculator's integer input did not match. This supplies DOBs to the **existing** pinned midpoint age calculation, rather than jumping the full integer year or changing its age curve. No performance, availability or market assumption is changed.

| Player | Age input | Verified age | Current FV | Candidate FV |
| --- | ---: | ---: | ---: | ---: |
| Teddye Buchanan | 23 | 24 | 2,197 | 2,415 |
| Walter Nolen | 22 | 23 | 1,813 | 2,002 |
| Montez Sweat | 29 | 30 | 3,757 | 3,533 |
| Zach Sieler | 30 | 31 | 2,820 | 2,640 |
| Minkah Fitzpatrick | 29 | 30 | 2,463 | 2,334 |

The dates agree across NFL records, the exact player-ID crosswalk and the public player cache. [The per-player audit](release.json) links the NFL or team record. With the same reviewed identity, position and DOB and a valid historical roster timestamp, the stale provider integer cannot undo the reviewed age. Wrong IDs, DOBs, position fields, stale result dates and hypothetical scenarios are covered separately. Walter Nolen's explicitly verified “III” spelling is accepted only for his exact ID; there is no general suffix removal.

Fixture replay:
 
    python3 model/releases/cal34-verified-non-rb-age-custody-v1/verify_age_data.py base-index.html index.html
    node model/releases/cal34-verified-non-rb-age-custody-v1/verify_age_quotes.cjs base-index.html

No other value shifts, age-curve coefficients, draft picks, scoring, owner anchors, or frozen studies changed. This is independent of CAL32 and CAL33. If combining drafts, rebuild the deterministic sensitivity centers and re-run all scope tests on the combined source; do not force a generated-file merge.
