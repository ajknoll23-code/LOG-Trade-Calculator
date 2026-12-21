# Package robustness: interior evidence before price changes

This is the reproducible study behind the separate [no-reprice proof draft #112](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/112). It does not change package economics and is **not included** in the main no-price review stack #111. Add it only if its limited additional sensitivity warning is wanted.

The existing robustness badge has a conservative mathematical certificate for all points or reports a concrete fragility witness. Corners can miss a discontinuous eligibility region strictly inside a rectangle. This study added capped single-asset, integer-FV tests near exact package eligibility and composition breakpoints. It **did not** convert quiet probes into confirmation. The current center remains unchanged.

- 9,600 offers selected with published exact-center ranges: **70** additional witnessed changes beyond corners, including **three** directional reversals. [Receipt](PUBLISHED_BAND_WITNESSES.json).
- Independent fixed synthetic bands: **96** additional witnesses, **41** opposite outcomes. [Receipt](SYNTHETIC_BAND_WITNESSES.json).
- 23,806 finite robustness shapes, including neighborhoods designed to sit near live thresholds: **6,489,273** exhaustive discrete points checked for certified boxes, no false certificate or invalid witness found. [Receipt](INTEGER_CERTIFICATE_CHECK.json). This extends functional verification, not an economic or statistical proof. These counts are not an estimate of real offer frequency.

Reproduce the first two using `node replay_interior_witness.cjs <pinned-main> <preview_board.json> <output.json> [optional-published-value-uncertainty.json]`, where the preview board comes from the [exact W14 release check](../overnight-release-check/README.md). Reproduce the last using `node check_certificate_integers.cjs <PR-112-worktree> <preview_board.json> <output.json>`.
