# Price-neutral retirement of role labels: executable prototype

**Review only.** The [verified usage display draft](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/106) is a separate change. This prototype makes the canonical price independent of later edits to subjective role strings, while keeping today's quotes exact. It is not evidence for any new player price. Do not paste it into the live calculator.

## Approaches tested

1. The earlier unqualified deletion cut 80 quotes, sometimes by thousands. It did not solve Bryce's stale production. Reject it.
2. The independent migration starts from measured production where available. For existing exceptional estimates, it explicitly preserves numeric carryforwards (29 missing-production estimates, 49 numeric floors and 3 legacy young-RB policy records; some have no current quote effect). These are disclosed historical priors, neither confirmed production nor owner-pinned prices. It does not infer performance from any current label, snap threshold or other UI text. "What-if" can keep user-selected assumptions.
3. A raw-input equality guard alone would accidentally reintroduce the old .150000→.150001 pricing cliff. The safer prototype uses the numeric carry as a monotone floor until a reviewed exact player/position/raw receipt intentionally retires it; a stronger numeric input above the floor flows through. Neither a small rounding bump nor a display edit can silently lower the quote. The synthetic receipt gate is a specification and test fixture only, not authority to submit or accept live evidence.

A later, thin-history case may have a *different* numeric prior once measured evidence validates it. The proof tests wrong ID, wrong raw, stale and future-dated receipts rejected and one exact settled synthetic receipt accepted. No live successor is furnished. Unverified aliases must not borrow another player's provisional input.

## Verified in a temporary checkout

- **565 static and 661 hydrated quotes** unchanged in all three load orders, repeated on the pinned date plus Dec. 22, Dec. 25 and Jan. 1 with identical source data. Owner price pins preserved. Exact 661 × 7 = 4,627 role-only mutations compared against unchanged prices. Normal user-authored what-if role changes still affect the hypothetical price.
- **780 same-player monotonic raw probes**, including the legacy cutoff, passed. Synthetic Emmett Johnson: public 1,077 exact, an unrelated quote ID cannot borrow the prior; a valid stronger measured input flows without a role edit and remains unchanged if the label says Elite. That 1,469 mechanical example is **not** the 1,428 peer case or a reprice recommendation.
- The isolated Python analogue independently matched all **565** incumbent static FV values and passed **3,955** role-only mutation checks. See [native receipt](ROLE_TRANSITION_RECEIPT_DEC21.json) and [Python receipt](ROLE_TRANSITION_PYTHON_DEC21.json).

## Remaining release work

Wire the same policy into real JS **and** consumed Python snapshot valuation, free-agent mirror and market/evidence builders before proposing production. Recheck no-label edit invariance at the browser entry points and in generated artifacts. Keep legacy carryforwards visible as provisional; let only an explicitly reviewed input release retire them. The old RB age-policy cliff and package cliff are distinct investigations. Do not treat a mechanically price-neutral migration as a reason to change player prices tonight.

Run in this directory: `node role_independent_fv_preview.cjs /path/to/pinned-main /tmp/role-transition-receipt.json`; then `python snapshot_role_parity.py /path/to/pinned-main /tmp/role-transition-receipt.json /tmp/role-transition-python.json`. Pinned published source: `621384bc79e47c7fae27e2c8269ca8b3b54c2541`.
