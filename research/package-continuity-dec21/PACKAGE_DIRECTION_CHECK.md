# A package can favor Jeanty without making him a 14,430-FV player

The [warning draft](https://github.com/ajknoll23-code/LOG-Trade-Calculator/pull/115) leaves the existing verdict in place. This research-only comparison checks whether a direction survives **every nonincreasing rank discount**, rather than choosing a giant premium or trusting raw sums alone. It does not replicate a vendor's formula and does not claim managers agree.

1. Order the players by their quoted FV, strongest first. Count any pick at its face value, not as a disposable bench player.
2. Compare totals after keeping the first player, first two, first three, and so on. Pad a shorter side with zeroes. If Jeanty leads every such comparison, he can’t fall behind under a weighted sum whose best player counts in full and whose later players get progressively less or equal weight.
3. If the comparisons favor different sides, report **“depends on how you value depth,”** not a new fair-value price. Team-specific cuts stay a separate step.

Mathematically, for ordered weights (1=w_1\ge w_2\ge\cdots\ge w_n\ge0), the difference of the weighted sums is a convex combination of the prefix differences: weights (w_k-w_{k+1}) on each prefix and (w_n) on the full sum. Adding a fixed pick difference to each prefix preserves the statement. With a common depth floor (lambda), blend the full sum at weight (lambda) and a prefix weighting at (1-lambda). The extrema are attained by actual members of that family. The total **ratio** can similarly be bounded by evaluating each prefix vertex: a ratio of positive convex combinations is a weighted mean of the vertex ratios. In scope, this gives exact possible direction and percentage bands, not a finite sampling claim.

### The outcome that matters

| Jeanty vs. Bryant + Pitre + Fields | Raw lead | Direction within all decreasing-rank discounts |
| --- | ---: | --- |
| Fields 1,004 (live price) | Jeanty +535 | Jeanty |
| Fields 1,355 (first reprice draft) | Jeanty +184 | Jeanty |
| Fields 1,510 (earlier test quote) | Jeanty +29 | Jeanty |
| Fields 1,510 and fourth piece worth 455 | Package +426 | Depends on the weight assigned to depth |

At 1,510, if no piece is credited below 80% of its base price, Jeanty's relative lead ranges from **0.4% to 11.2%**. That's within LOG's fair or slightly-favors-Jeanty labels, not a strong-favor call *under that stated cap*. Under more severe discounts the strength can be greater. The 80% floor is illustrative, not a calibrated league-wide parameter.

### Checks and limits

- Tested 60,000 seeded cross-topology offers, mirrored sides, independently sampled ordered weights and ratio bounds. Zero certificate contradictions, including the separate pure-player comparison against the cubic and tier-weighted norms. Do not extend the guarantee to arbitrary opposing roster preferences or proprietary market algorithms.
- The original V6 research intentionally sampled packages with prefix crossings; this check certifies **none** of its 1,800 votes. In the older broader archives the mechanically stable side did not reliably win the human ballot. This is a **transparent reasoning aid**, not a market result or default verdict replacement. [Spent-ballot diagnostic](CERTIFICATE_ARCHIVE_RESULTS.json).
- Injected only into the browser fixture: 320/390/1280 px real UI shows “Side A stays ahead” for the three and “Depends on how you value depth” after adding the 455 piece. Engine verdict, saved storage and quotes are unchanged. [Browser receipt](DOMINANCE_BROWSER_RESULTS.json). No live site or draft application code changed.

[Exact fixtures and diagnostics](DOMINANCE_RESULTS.json).
