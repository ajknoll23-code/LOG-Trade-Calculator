# Combined LOG FV review

**Draft only.** This combines three independent candidate pieces in approval-ready form without promoting any research formula or changing a live branch.

1. CAL32: six conservative production/availability changes.
2. CAL33: two exact roster-verified IDP changes, without adding canonical static players.
3. CAL34: five DOB and age-input corrections fed into the already-deployed midpoint age calculation.

The component release notes have official source evidence and exact before/after values. The combined scope check proves 11 named static value changes, two named roster-only production changes, and no other static quote, draft policy, position-weight, production control, owner anchor or model-lineage drift. Seven actual roster-load paths and the public free-agent valuation mirror were checked. The 11 affected static range centers were recalculated with the existing uncertainty math.

Run from the repository root using a local, pinned base index file:

    python3 model/releases/cal35-combined-fv-ready-review-v1/verify_combined_scope.py base-index.html index.html
    python3 scripts/validation/repo_regression_checks.py

A prepared combined pass does not authorize deployment or prove uniquely correct market prices. Recheck new player status and the exact current main base before approving any merge.
