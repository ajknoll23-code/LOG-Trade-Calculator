# Verify the real snap denominator without guessing

The [existing role census](../ROLE_SNAP_AUDIT_W14.md) used the mean of rounded PFR game-level percentages. This companion independently reconstructs team snap denominators from the full PFR team/kickoff fixture: given player snaps s and a source percentage p rounded to an integer, a candidate integer team count n must satisfy 2 × |100s − pn| ≤ n for every row. Keep a denominator only if the intersection admits exactly one integer. Do not use the highest player count as a guessed team total. Opposing offense and defense totals must reconcile where both are available.

- Exact full-club game scope: 416 club-games, 415 unique offensive denominators, 416 defensive, 414 special-teams. The 415 complete independent opposing offense/defense checks all agreed. 3 non-unique/inconsistent unit receipts were left out, not “fixed” by guessing.
- **604** positive-snap quote rows have a unique relevant team denominator for every active game. The remaining roster cases keep the already labeled simple game-percent average, a partial coverage note, or an unavailable state. A denominator can't turn an absent game into a zero.
- **Anzalone 99.10% weighted across 13 games, Bryce 97.32% across 13**, confirming their observed roles. **Trotter 66.51% weighted across nine games with defensive snaps; 51.13% across his 12 recorded rows including three explicit zero-snap defenses.** Latest three active games: 78.44%. That's much more informative than calling him “full time.”
- **Emmett 41.17% weighted** across 13 games; participation does not settle touches (only one carry each in W13/W14). Travis Hunter's WR snap share of 12.29% is explicitly offense while the pair's displayed LOG PPG includes all actions. Kickers use their own unit, never an offensive or defensive snap threshold.

The refinement confirms the useful headline while improving the definition for extreme short-game cases. It does not change a role label, a displayed value or the next-season workload assumption. [Receipt and largest deltas](WEIGHTED_SNAP_RECEIPT_DEC21.json).

Run `python reconcile_snap_denominators.py <public-source-dir> <research-fv-bulk-reprice-dec21> <snap-2026.csv> <scratch-receipt.json>`. Only the verified W14 cohort is used; don't apply this to a partially closed Week 15 board.
