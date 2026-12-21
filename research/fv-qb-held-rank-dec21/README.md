# Do verified starting QBs need a Fair Value blend for weekly production?

**No change.** This answers a narrow question after the senior-tier review flagged Purdy and Burrow: among measurable incumbent QBs, does adding a little recent starting production to executable, dated static Fair Values produce better next-week ordering than simple recent production? It is not a price-calibration test.

Latest values must already have existed after the prior fully scheduled NFL week and before that week's first kickoff. Crosswalk matches must be one-to-one, same-position, high-confidence exact Sleeper ID with no known name collision. A QB must have at least two recent games in the same NFL club with at least 55% of recorded offensive snaps; at least three such games season-to-date. The evaluation requires that next-week QB to play 55% on that club and have an observed official stat row. This measures **production when the job persists**, not the chances of playing or production after an injury exit. Stats are converted by the league's published scoring settings. No missing player or missing majority-snap proof becomes a zero.

The fixed estimates are static FV rank, a recent four-week QB scoring rank, an active season-to-date QB scoring rank, and two unrefitted 70% FV / 30% production blends. Score how often each puts the higher-scoring QB above his peer; ties get a half. Prospective AFC/NFC slate results for W15 were not complete at capture, and W14 has no valid archived pre-kickoff board after the previous slate, so the later block is W11–13 rather than padding coverage. There were 55 QB-weeks and 482 pairs in that check. Earlier weeks are diagnostics, not selected retraining.

| Signal | Correct held-out next-game order |
| --- | ---: |
| Dated archived FV | 49.79% |
| FV + recent form | 52.59% |
| FV + season form | 51.56% |
| Season-to-date majority-game production | 53.11% |
| Recent majority-game production alone | **54.98%** |

Recent blend minus the recent-only approach is −4.41 to −1.19 percentage points on a three-week repeated-week bootstrap; the time block is small, many players repeat, and the finding should not be interpreted as precise future uncertainty. Recent-only won each of the three held weeks against that blend; there is no basis to change dynasty values. Current team roles remain useful in the separate weekly lineup tool.

Dataset references: [public Sleeper league/stats](https://docs.sleeper.com/), [nflverse schedule](https://github.com/nflverse/nfldata/blob/master/data/games.csv), and the committed [point-in-time LOG model captures](../model-history/snapshots/). To reproduce: `python evaluate.py REPO SOURCE`; SOURCE contains league.json, games.csv, weekly/1.json through weekly/15.json. Exact source file hashes are included. No raw third-party data is published.
