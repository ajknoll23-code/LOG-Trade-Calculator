# LOOG Weekly Newsletter — LOG style PDF refresh

This refresh removes the “Unrostered players to investigate” section from all newsletters and redesigns the newsletter HTML/PDF output so it follows the LOG Calculator look and uses the same LOG logo asset/path already used by the site.

## What changed
- Removed the “Unrostered players to investigate” section from every edition and every output format.
- Updated newsletter presentation to use a LOG Calculator-style visual system for PDF/HTML output.
- Preserved all safety gates: 12 teams, 6 matchups, correct league ID, final-score gate for post editions.
- No email sending.

## Manual follow-up
Upload `A-NL01R4.yml` under `.github/workflows/` to activate the recurring PDF-only workflow.

## Legacy public schedule retired (2026-12-29)

A-NL01R2 no longer runs automatically. The canonical current newsletter lives in the owner's private LOG-Newsletter-Private repository; do not use the legacy public renderer for playoff weeks with independent or unassigned teams. Manual historical six-pair previews are still available, with the original validation and sending authorization gates unchanged. The separate read-only LOG Newsletter Data Sync V1 remains scheduled and records unassigned playoff teams explicitly without inventing pairings.
