# LOG NEWSLETTER — OWNER-APPROVED CANONICAL DESIGN
Approved December 3, 2026. Applies to **every future War Room and Aftermath** PDF. Supersedes earlier sparse newsletter styling.

## Source of truth
Exact visual master: `LOG-Week13-War-Room-PUBLICATION-FINAL.pdf` (11 pages; US Letter portrait; SHA-256 `f3d2235ba158b2e3a79e63b249e48fdd38799eece649e2037f151c01efd5ee9b`). Do not use the pre-QA BRASH draft or the older Week 13 Revised PDF as the visual reference.

## Visual specification
- Dark full-page midnight navy `#0B1C2C`, deep navy `#081724`, raised cards `#102B40` / `#142E43` / `#19374E`. Bright coral `#FF705E`, gold `#F6C17B`, white `#FAFBFC`, muted text `#C0D0D8` and `#8BA4B5`, chart aqua `#87C8D0`.
- Roboto Condensed Bold for poster-sized headlines/score numerals; Lato regular/bold/black for body, labels and verdicts. Embed fonts (never distribute font files).
- Strong LOG masthead and repeated footer, page `NN / TOTAL`, consistent 35–40 pt margins; jumbo headline, small kicker, compact scorecards, 2 short paragraphs, coral-accented punchline callout and coral verdict bar.
- Editorial mix **75% brash roasting; 15% bold opinions; 10% verified stats**. Jokes first, numbers as ammunition. Make each matchup's headline, angle, punchline and closer genuinely different; no fabricated player or owner actions.

## Every edition
Preferred 11-page structure: (1) dramatic cover with weekly/season overview and matchup of the week; (2–7) six complete one-page matchup articles; (8) aligned 12-team standings (W-L, H2H, median, PF, Max PF); (9) offensive powerhouses ranked bars (total offense including kickers); (10) defensive powerhouses ranked bars (total IDP); (11) weekly prize winnings and season awards. Do not silently drop a needed page merely to force the count. Fix wrapping and clipping, keep text readable on phones, and add PDF bookmarks.

### War Room
Label masthead THE WEEKLY WAR ROOM. Each matchup ends with a quotable roast and **MY PICK / TEAM**, visibly identified as editorial opinion rather than a statistical projection. Upcoming games must never be presented as already decided. Reference actual starters only from a completed week.

### Aftermath
Use the **exact same visual design** with masthead THE AFTERMATH. Replace the preview pick bar with visually identical **THE VERDICT / RESULT** or **WINNER / LOSER** bar. Include confirmed final scores, actual current-week starters, meaningful H2H and median effects, and an earned group-chat roast—not invented lineup decisions or alternative outcomes.

## Required production QA
Validate actual team names, six pairings, 12 unique teams, dynamic week, scores, starters, prize totals and source evidence; preserve historical and private-data gates. No private FA board, watchlists or paywalled scouting data. Render and inspect all pages for overlap, orphaned text, huge empty space, table alignment and readable type. Preserve final punchlines (no dry numbers after the joke). Do not publish without explicit owner approval.

**Implementation notice:** Saving this contract does not automatically rewire older NL47/NL62 or other GitHub rendering workflows. Those must be adapted and regression-tested for *both editions* before an automated run is claimed to use the new master template.
