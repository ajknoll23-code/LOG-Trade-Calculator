# Top-of-board blind spot in the market check

A 25-percentile rule has an important blind spot: it can miss a large disagreement within the upper tier of a crowded position. On Dec. 20 at 6:38 p.m. Arizona, 307 offensive players still matched by exact format, position and Sleeper ID across LOG, [FantasyCalc](https://fantasycalc.com/trade-value-chart) and [StatChasers](https://statchasers.com/dynasty-command/help/dynasty-values-api). All 42 original flags repeated on that refresh. Separately, compare fixed tier boundaries:

- A top-six versus outside-top-12 crossing, agreed by both outside boards.
- A top-12 versus outside-top-24 crossing, agreed by both outside boards.
- A tied rank is eligible only when the entire tie block clears a boundary.

There were 14 tier cases. Five already appeared in the current percentile flags; nine materially new cases were added to the cards. They are a dated risk signal, not automatic adjustment points. Moving the outer boundaries to 18 and 30 rank places leaves the most obvious WR lead, Justin Jefferson; the less extreme borders are not independently validated tiers.

| New tier case | LOG FV | LOG rank within matched position | Direction on both outside boards |
| --- | ---: | ---: | --- |
| Dak Prescott | 5,489 | QB5 | Lower |
| Brock Purdy | 4,902 | QB13 | Higher |
| Joe Burrow | 4,648 | QB16 | Higher |
| Bo Nix | 5,341 | QB6 | Lower |
| Kenneth Walker III | 4,689 | RB13 | Higher |
| Bhayshul Tuten | 3,165 | RB28 | Higher |
| George Pickens | 5,864 | WR5 | Lower |
| Justin Jefferson | 3,663 | WR32 | Higher |
| Malik Nabers | 4,042 | WR28 | Higher |

**Cases worth separating:**

- **Brock Purdy:** strong agreement plus evidence on the field. Through Week 14 the read-only Sleeper scoring replay gives 24.06 LOG points per offense-active game. His Week 15 box score gives 24.98 LOG points, and [San Francisco confirmed 327 passing yards and three TDs](https://www.49ers.com/news/49ers-extend-winning-streak-to-seven-on-thursday-night-football-takeaways-from-sfvslac). This is the strongest QB revaluation candidate, but a market tier does not determine an exact FV delta.
- **Joe Burrow:** the Bengals reported 3,759 yards and 30 TD before Week 15, and [limited rib-related practice but no game designation](https://www.bengals.com/news/week-15-2026-injury-report-panthers-bengals). The LOG replay has 24.42 points per offense-active game through W14 against 17.55 from W11–15. The prior [adverse release stress](../../model/releases/cal28-log-qb-role-followthrough-2026-w15-v1/release.json) did not support lifting his production input. Starting is confirmed; giving a recent down stretch more or less weight is still a model choice.
- **Justin Jefferson:** Minnesota's [official season log](https://www.vikings.com/team/players-roster/justin-jefferson/logs/) and [Week 13 game report](https://www.vikings.com/news/justin-jefferson-passes-randy-moss-for-2nd-on-vikings-receiving-yardage-list) corroborate established starter usage. His four-game LOG average was 18.50 through W14, but excluding the 38.90-point game makes it 11.70; don't treat a single spike as a complete valuation correction. His role now reads Starter instead of Rotational. **Matthew Golden** likewise reads Starter instead of Understudy: the [official team profile](https://www.packers.com/team/players-roster/matthew-golden/) documents 11 starts and 1,122 receiving yards in 13 games before W15. Both metadata changes were replayed at identical FV across static and all roster orders.
- **Malik Nabers:** the [Giants confirmed a Week 15 touchdown](https://www.giants.com/news/instant-analysis-giants-defeat-browns-21-13-nfc-east-standings). The public Sleeper line had 6 for 94 and the score; useful current-role evidence, not an injury-risk prediction.
- **Walker and Tuten:** the [Chiefs profile of their Monday matchup](https://www.chiefs.com/news/five-things-to-watch-on-monday-patriots-vs-chiefs) had Walker nine rushing yards shy of 1,000, with no assumption that the unplayed Monday game was final. Tuten had recently missed time and [Jacksonville noted he was still limited in Week 15 practice](https://www.jaguars.com/news/the-first-thing-is-accuracy-grant-udinski-on-quinn-ewers-prep-for-week-15-vs-texans). A higher market tier doesn't erase availability.
- **Dak, Nix and Pickens:** be cautious about treating the outside label as a sell instruction. The same LOG replay has 22.22, 15.04 and 13.65 LOG points per offense-active game through W14 respectively. Dallas and Denver sources confirm ongoing roles: [Prescott](https://www.dallascowboys.com/team/players-roster/dak-prescott/), [Nix](https://www.denverbroncos.com/team/players-roster/bo-nix/logs/), [Pickens](https://www.dallascowboys.com/team/players-roster/george-pickens/logs/).

The point samples are a diagnostic using public [Sleeper regular-season stats](https://docs.sleeper.com/) and exact LOG scoring weights, not an evaluation of executable prices. No missing offensive appearance is inferred. Only counts, published LOG quotes and categorical agreement are shown. To reproduce the tier math, run the earlier private cardinal replay with `PRIVATE_DETAIL=1` and then `node compare.cjs replay.json fc.json sc.json`. Reusable thresholds and exact audit results are in [receipt.json](receipt.json). No pricing or package formula changed.
