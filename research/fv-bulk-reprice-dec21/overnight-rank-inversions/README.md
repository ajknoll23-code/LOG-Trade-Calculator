# Where the broad reprice disagrees with its own football forecasts

The all-position W14 shadow uses the *change* from prior-year-only to refreshed point forecasts to tilt prices. That can move a player's price above a nearby peer who still has more projected points in both versions. Ordered pairs reveal this failure mode; they do not assume football points are equivalent to trade prices.

Using near-quote pairs (within 25% at the same position and three years of age), require exact NFL/LOG position, at least six prior-season games, eight active current games and recent activity. Only pairs touching a broad-moving quote enter the 585-pair scope. Keep the documented named proposals fixed and scale only the budget-neutral broad arm. Scale rounding preserves each position's total, sign and individual cap. This is sensitivity analysis around W14, not a tuned price policy.

| Fraction of original broad adjustment | Strict order flips vs current | Both point forecasts support new order | Both still support old order |
| ---: | ---: | ---: | ---: |
| 0% (named cases still active) | 7 | 5 | 2 |
| 25% | 26 | 21 | 4 |
| 50% | 46 | 39 | 4 |
| 75% | 68 | 55 | 9 |
| 100% | 84 | 69 | 10 |

The remaining flips have disagreement between the two models. The strict narrow scope (15% and two years) finds eight opposed flips; the wider one (35% and four years) finds twelve. Example: Matthew Golden **3,111** and Jalen Coker **3,091** become **3,111** and **3,222** even though the two model versions project Golden ahead by **82.3** and **137.6** discounted LOG points. This is a flag to inspect Coker, not proof Golden should be more valuable. Golden's recent prior review kept his quote fixed, producing a rank crossing even though both refreshed forecasts favor him. Drake London vs. George Pickens is a closer model disagreement; don't lump them together.

Most W14 moves push ranks toward the internal football projections, as one would expect from a policy derived from the same inputs. This is not an external validation or a justification to select 50% after seeing these data. Keep pair conflicts as a row-level review gate alongside availability, market context and actual observed trade evidence. No live value was changed.

[Exact receipts](RANK_ORDER_SHADOW_DEC21.json). Run `python price_order_shadow.py ../W14_REPRICE_BOARD_DEC21.csv ../ALL_PLAYER_INPUTS_W14_DEC21.json <out.json>`.
