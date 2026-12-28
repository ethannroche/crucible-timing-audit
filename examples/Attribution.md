# What did the sector choices contribute?

The rotation strategy grew 12.87% per year after modeled costs in 2011–25. A rule holding the same fraction in stocks each month, split equally across all ten industries, grew 12.10%. The **0.77 percentage point difference** is sensitive to the history observed. A paired 12-month block resampling range runs from −0.66 to +2.24 points. The original market comparison still fails.

| One-way cost | Core | Same equity allocation | Always invested equally | Core minus same allocation | 95% resampling range |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20 bp | 12.87% | 12.10% | 12.56% | +0.77 pp | −0.66 to +2.24 pp |
| 50 bp | 12.38% | 11.89% | 12.41% | +0.49 pp | −0.97 to +1.99 pp |

At 20 bp, the 0.31 point advantage over always holding equal industries breaks down into +0.95 from sector choices before costs, −0.41 from changing the cash allocation before costs, and −0.23 from the difference in modeled costs. The last term includes the interaction of costs and compounding. At 50 bp it grows to −0.57 and the net advantage disappears.

This is a follow-up diagnostic using the same historical data. The comparison matches the already delayed risky target and cash share each month. It cannot match sector risk, volatility or turnover. It inherits dynamic market timing and is unsuitable as a passive market benchmark. Each book trades independently with drift, entry, final liquidation and modeled industry expenses. The sectors are hypothetical baskets. No trades were placed.

Run the following after preparing the two original ZIPs as described in the [setup](../README.md). Compare the output against [the 12 saved comparisons](Attribution.json). The [tests](../tests/test-attribution.py) reconcile the figures with the original study.

~~~sh
python -m crucible.attribution data > repeat.json
diff examples/Attribution.json repeat.json
~~~
