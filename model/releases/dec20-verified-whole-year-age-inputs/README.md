# December 20, 2026: verified age input corrections

Corrected 23 whole-year age inputs that were one year behind their date of birth, as observed on December 20 UTC. Exact Sleeper IDs match official player data and the public DynastyProcess crosswalk. Film, role, injury, position, forecast inputs, owner overrides, age curves, and continuous-age eligibility are not changed. [Receipt](receipt.json) preserves source digests and the exact rows. This is a factual input repair, not a model improvement study.

Every static and roster-loaded board has exactly nine material quote changes; the other fourteen age inputs only change the age displayed or leave the value in the same age band. A few older birthdays produce higher FV because the *existing* pre-peak curve reaches a higher value at the verified integer age. No additional formula was introduced.

Sample checks against published NFL/club data: [Kevin Coleman Jr.](https://static.www.nfl.com/image/upload/league/apps/league-site/media-guides/2026/2026-Record-and-Fact-Book.pdf#page=115), [Barion Brown](https://pro.nfl.com/players/player/00-0041099), [Dee Alford](https://pro.nfl.com/players/player/52272), [Nahshon Wright](https://pro.nfl.com/players/player/00-0036986), [C.J. Gardner-Johnson](https://pro.nfl.com/players/player/47888), [Kaleb Elarms-Orr](https://static.clubs.nfl.com/image/upload/chargers/k9ruocrsa5f1cemog9nr#page=80), [Shemar Stewart](https://static.www.nfl.com/league/apps/league-site/media-guides/2025/CIN.pdf#page=136), and [Haason Reddick](https://static.clubs.nfl.com/image/upload/buccaneers/okjvb1rsbgdqtipwrkkx#page=143).

Read-only compare from the repository root: `node scripts/validation/verified_age_receipt_delta.cjs BASE_CHECKOUT CANDIDATE_CHECKOUT`.

The optional vote/market and uncertainty feeds keep their own dated receipts. The calculator withholds any snapshot row whose old FV center no longer agrees rather than silently presenting it as current.
