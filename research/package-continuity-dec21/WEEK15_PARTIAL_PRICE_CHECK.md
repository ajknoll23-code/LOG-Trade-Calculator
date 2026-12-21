# Week 15 interim check: no broad reprice promotion

At the Dec. 21 morning check, the source schedule had **15 of 16 final games**. PFR via nflverse had reconciled snap rows for both teams in all 15 finals, so the *earlier* lack of snap receipts for completed games is resolved. The remaining game is New England at Kansas City on Monday night. The frozen candidates still use Week 14 inputs; this is a partial-week observational recheck, not a retrospective change to a production price.

Jointly audited unique PFR-to-Sleeper IDs, exact LOG scoring weights and played snaps for **439** existing quotes. Selected cases:

| Player | Current frozen FV | W15 LOG points | W15 usage |
| --- | ---: | ---: | --- |
| Bryce Young | 3,946 | 32.70 | 64 snaps, 89% offense; 340 passing yards and 4 TDs |
| Malachi Fields | 1,004 | 1.00 | 48 snaps, 81% offense; two receiving targets |
| Deion Burks | 1,676 | 1.00 | 28 snaps, 46% offense; one receiving target |
| Justin Jefferson | 3,663 | 15.40 | 70 snaps, 99% offense; ten receiving targets |
| Nico Collins | 5,490 | 6.20 | 50 snaps, 82% offense; seven receiving targets |
| Michael Pittman Jr. | 3,427 | 0.40 | 23 snaps, 28% offense |
| Jeremiah Trotter Jr. | 852 | 22.25 | 60 snaps, 100% defense with Baun out |

Fields and Burks tied; the workload gap remains. The [official gamebook](https://static.www.nfl.com/image/upload/v1797801471/gamecenter/ac605b63-4feb-11f1-abca-2c54536568a9.pdf) lists Burks as an opening starter; the realized 46% snap share is a better description of his usage than a binary label. Bryce's week supports the direction of the change, not an exact dynasty quote. Jefferson versus Nico supports the same directional concern but one game is not sufficient for a broad formula change. Trotter's production still needs to be separated from the probability he retains this job when Baun returns.

For the 60%-or-more participants, the 77-player research board improved latest weekly ordering for WR and LB, but lost ground for RB, TE, DL and DB and left QB unchanged. The three-price candidate improved one qualifying QB ordering and slightly worsened net WR ordering in this single partial week. No result should be read as a statistically independent price validation. It uses the public [NFL Week 15 schedule](https://www.nfl.com/schedules/2026/by-week/week-15), [NFLverse snap files](https://github.com/nflverse/nflverse-data/releases/tag/snap_counts), [DynastyProcess player IDs](https://github.com/dynastyprocess/data/blob/master/files/db_playerids.csv), and [Sleeper raw stats](https://api.sleeper.app/v1/stats/nfl/regular/2026/15). For Bryce's passing line see [NFL Pro game report](https://pro.nfl.com/games/game/ac9e3e14-4feb-11f1-abca-2c54536568a9); for Jefferson see [NFL game logs](https://www.nfl.com/players/justin-jefferson/stats/logs/2026/).

No quote, release, or roster changed. Recheck after the remaining final and verified snap coverage. See `week15_price_check.py` and the aggregate receipt for exact inputs, scored categories and conditional ranking results.
