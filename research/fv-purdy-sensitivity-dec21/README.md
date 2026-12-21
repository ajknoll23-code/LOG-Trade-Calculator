# Brock Purdy: test the best near-term revaluation lead

**Direction worth reviewing; no exact price shipped.** Purdy was QB13 among players matched to both outside boards, but QB4/5 on the comparable markets. Unlike a temporary fill-in, he signed a [five-year extension](https://www.49ers.com/news/49ers-sign-qb-brock-purdy-to-five-year-extension) and the club reports [it runs through 2030](https://www.49ers.com/news/brock-purdy-shares-how-he-found-out-about-his-contract-extension). The Week 15 team recap confirmed [327 yards and three passing TDs](https://www.49ers.com/news/49ers-extend-winning-streak-to-seven-on-thursday-night-football-takeaways-from-sfvslac). The release question isn't whether one game was good; it's whether an exact dynasty-price increase survives reasonable controls.

Apply current published LOG weights to independently dated NFL stat rows. A counting game requires QB eligibility, exact Sleeper ID and game date/club/opponent, and at least 55% observed offensive snaps. Full-year peer groups require eight such games; each 2026 half requires four. Within each peer group, remove each player's own top two games for the trimmed comparison. This is conditional on substantial NFL playing time, not a projection of health or availability.

| Window | Purdy's qualifying games | LOG PPG | Position rank | Rank after best two removed |
| --- | ---: | ---: | ---: | ---: |
| 2024 | 15 | 19.44 | 9 | 8 |
| 2025 | 9 | 20.89 | 7 | 14 |
| 2026 W1–7 | 7 | 21.77 | 5 | 4 |
| 2026 W8–14 | 5 | 27.27 | 1 | 1 |
| 2026 W1–14 | 12 | 24.06 | 3 | 1 |

For the direction stress, use the previously documented production transform (0.75 × relative points minus 0.10, bounded to 0.15–1.55). This is **not an exact replay of the previous release** because actual verified QB-waiver supply is too thin for a dependable replacement estimate. The two denominators instead bracket median scores among currently observed QB13–18 (17.682) and QB19–24 (15.135). Neither is asserted to be available on LOG waivers. The adverse-to-increase test drops two favorable games, halves non-pass TD points, retains four 2025 active-game equivalents and raises the denominator 10%; the harder stress drops three, retains six and raises it 15%. The inverse direction stress drops the two lowest games, keeps touchdowns and makes the denominator 10% easier.

- Purdy's stressed production measure is **21.14**. A one-third pull toward the new target would imply about **+70 FV** with the higher-scoring peer band or **+397 FV** with the lower band. The higher-band change turns negative under the heavier stress. We don't know enough about LOG's accessible QB replacement to choose either number.
- Bo Nix is a reasonable review in the opposite direction, but the easier peer band removes confidence in the decrease under the inverse stress. Joe Burrow's production concern is also benchmark-sensitive.
- Purdy's **4,902 remains unchanged**. The stronger argument is “review the quote first,” not “pay 5,299.” Even his strong per-game ranks don't recover the games he missed in 2025.

Reproduce with `python audit.py SOURCE`. The directory contains current LOG league scoring JSON and nflverse games.csv, plus actual [Sleeper player stat rows](https://docs.sleeper.com/) in y2024/ and y2025/ (1.json–18.json), and weekly/ (2026 1.json–15.json). Model math and peer-stress inputs are frozen in [receipt.json](receipt.json). This is a research review only; nothing in this directory feeds production values.
