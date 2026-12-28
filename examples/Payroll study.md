# When does a payroll gain turn into a loss?

[Read the offline report](Payroll%20report.html) · [Inspect all 564 months](../crucible/resources/Payroll%20vintages.csv) · [Check the archive comparison](Archive%20comparison.json)

**Nine initial gains became losses by the third sample estimate. Three were in 2025.** In the BLS table spanning January 1979 through December 2025, only 2002 and 2025 had three such months. In 2002 they were February, March and April. In 2025 they were June, August and December. Years refer to payroll months. December 2025 first appeared in [January 2026](https://www.bls.gov/news.release/archives/empsit_01092026.htm) and reached its third estimate in [March 2026](https://www.bls.gov/news.release/archives/empsit_03062026.htm).

In the opposite direction, 22 initially negative changes became positive. Together these account for **31 strict reversals in 561 comparable months**. August 2011 moved from zero to +104,000. That raises the count to 32 for a positive versus nonpositive rule. A zero is neither a gain nor a loss.

## Reproduce the main count

From a source checkout with Python 3.11 or later. No external packages, accounts, keys or downloads are needed.

```sh
python -S -m crucible.payroll
python -S -m crucible.payroll --html audit.html
```

Use a new output path. JSON includes the exceptions, revision arithmetic, all reversals, matched comparisons and sensitivity grid. To check the calculation by hand in a spreadsheet, take one row per reference month, remove the three exceptions below, and count rows where column B times column D is below zero.

## What changes when the archive changes?

[Vertex Data Consulting](https://www.vertexdataconsulting.com/research/payroll-revision-reversals) counted three reversals for 2016–25. We reproduced that count with its payroll CSV and separately with the Philadelphia Fed EMPLOY workbook. Values and missingness matched across all 360 release fields. These two files share a source.

| 2016–25 coverage | Comparable pairs | Months with opposite signs |
| --- | ---: | --- |
| Philadelphia Fed / Vertex | 116 | Sep 2017, Jun 2025, Dec 2025 |
| BLS restricted to those months | 116 | Sep 2017, Jun 2025, Dec 2025 |
| All available BLS pairs | 119 | Sep 2017, Jun 2025, Aug 2025, Dec 2025 |

The BLS table adds July, August and September 2025. The other files lack a third estimate for July and August and both endpoints for September. October lacks the first in both sources. We did not infer a cause for any archive gap. Three other cells differ in February–April 2020. See the [values](Archive%20comparison.json). No shared month changes reversal status. We do not merge sources.

The extra case can be checked without the workbook. BLS puts August 2025 at [+22,000 on September 5](https://www.bls.gov/news.release/archives/empsit_09052025.htm), [−4,000 on November 20](https://www.bls.gov/news.release/archives/empsit_11202025.htm), and [−26,000 on December 16](https://www.bls.gov/news.release/archives/empsit_12162025.htm). The first revision was a reduction of 26,000. The third estimate itself was −26,000. The delayed second report illustrates why a calendar offset cannot substitute for the release date.

For comparison, June 2025 moved from [+147,000](https://www.bls.gov/news.release/archives/empsit_07032025.htm) to [+14,000](https://www.bls.gov/news.release/archives/empsit_08012025.htm) to [−13,000](https://www.bls.gov/news.release/archives/empsit_09052025.htm). The second release still showed a gain.

## Optional replication with external files

Download the [Philadelphia Fed's first, second and third release spreadsheet](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ) for monthly changes in thousands, under EMPLOY. Use the DATA tab, columns A–D. The last column is a later vintage. The checked workbook notes say November 9, 2026. The [Vertex CSV](https://www.vertexdataconsulting.com/labs/revisions/monthly.csv) is linked from its December 15 study. The comparison reads only payrolls and does not redistribute either file.

```sh
python -S -m crucible.archives employ_level_first_second_third.xlsx monthly.csv
```

The comparison checks exact editions before parsing. Newer files may differ. If the source changes, compare coverage and units before reporting a new result. The saved JSON records the original comparison. The automated fixture test reconstructs differences from this description and does not independently download either file.

| File | SHA-256 |
| --- | --- |
| Fed XLSX | `142bdb8cbf06a40415dfd424d7f139b663b11491732403dc30cc89ca175a150e` |
| Vertex CSV | `d324eb177507d9e6c0f6f29d95240733ac3841b36904017568a97f4dbea2befb` |
| BLS extract, UTF-8 with LF | `97ae3ddfb96af62f94b32a8801404dff9a4ae65771082cd5e2a2d7a774e34636` |

## Time, coverage and zero

- Among 559 months with all three estimates present and nonzero, 31 first estimates and 15 second estimates opposed the third. Seventeen first disagreements disappeared at the second estimate. Fourteen persisted. Only May 1999 added a disagreement (+11,000, −5,000, +28,000).
- In 64 months the initial change was nonzero and within 50,000 of zero. Twenty reversed. Among the 496 larger initial changes, 11 reversed. Skipping the smaller figures also discards 44 stable directions. The [report](Payroll%20report.html) displays five cutoffs. These are retrospective checks on one sample, without a preselected winner or claims of future reliability.
- The 2003 sample change splits the series into two stretches, with 21 reversals in 290 comparable months and 10 in 271. Business cycles and survey conditions differ. The split cannot establish a causal effect. For other measures of revision size and historical volatility see the [San Francisco Fed](https://www.frbsf.org/research-and-insights/data-and-indicators/revisions-to-payroll-employment-gains/).

## Data ledger

Source · U.S. Bureau of Labor Statistics, [Current Employment Statistics revisions table](https://www.bls.gov/web/empsit/cesnaicsrev.htm), December 4, 2026 edition, accessed December 27, 2026. The extract covers full calendar years beginning with the first available year and ending before the unfinished 2026 observations. It uses the first eight table columns. Month and year become YYYY-MM. The first three numerical columns give seasonally adjusted changes in thousands of nonfarm payroll jobs. The next three give revisions. Cells keep their source markers. The unadjusted columns, annual means and summary rows are omitted. To compare a fresh copy, paste the yearly tables into a UTF-8 tab-separated file, retaining the original English month and year columns. Run `python -S -m crucible.payroll --compare table.tsv`. Source rows can be in any order. The check fails on changed, missing or duplicate months within the window.

| Month | Treatment |
| --- | --- |
| March and April 2003 | Omit both. The redesign leaves no comparable third estimate. The displayed zeros are placeholders for this comparison. |
| August 2011 | Keep the genuine zero in the denominator. |
| September 2023 | The displayed 297 and 262 differ by −35. The table prints −34 for that revision. Retain the cells, flag the discrepancy and use only the estimates to classify signs. |
| September 2025 | First and third present. Include for that comparison only. |
| October 2025 | Omit. The first column is missing. BLS footnote B labels the second-column entry as the initial release. Do not silently move it to another column. |

This exercise compares signs of published estimates. Subsequent benchmarks can change them again. A small positive estimate need not represent a statistically significant gain. The audit does not model returns or simulate the entire release calendar. For a trading study, timestamp each vintage at actual availability, add delivery delay and run the [availability check](../README.md) before computing exposures.
