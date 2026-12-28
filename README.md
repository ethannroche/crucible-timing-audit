# Crucible | Can tomorrow change yesterday’s decisions?

**Three payroll gains for 2025 had become losses by the third estimate.** Only 2002 had as many in the available 1979–2025 BLS comparisons. In 561 comparable months, nine gains became losses and 22 losses became gains. A backtest using the later number on the first release date changes what was knowable.

[Open the offline payroll report](examples/Payroll%20report.html) · [Check both sources and the exclusions](examples/Payroll%20study.md) · [Inspect the 564 rows](crucible/resources/Payroll%20vintages.csv)

Run `python -S -m crucible.payroll` with Python 3.11+ from a checkout. The audit explains why two archives give three versus four reversals for 2016–25 and lists every changed direction. Published estimates can still change in later benchmarks.

## Does lower turnover improve the strategy?

[See all six return paths](examples/Rotation.html) · [Decision rules](examples/Strategy%20protocol.md) · [Annual results](examples/Rotation.json) · [Accounting checks](tests/test-rotation.py)

In the retrospective 2011–25 period, a 60% diversified industry allocation with a 40% momentum sleeve cut annual trading from 4.61 to 1.45 times capital. With 20 basis points per traded dollar and 10 annual basis points of industry drag, hypothetical compound growth rose from 12.66% to 12.87%. The broad market returned 13.86% before costs. The primary rule **failed** its comparison. At 50 basis points it also trailed equal industries. The 95% paired block range against the market ran from −3.90 to +2.27 percentage points per year.

Use the [industry](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_10_ind_port.html) and [factor](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html) files from Kenneth French’s Data Library. Place the original [ten-industry ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/10_Industry_Portfolios_CSV.zip) and [factor ZIP](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip) in a local directory called data. After installing the dependencies below, run the following from the project root.

~~~sh
python -m crucible.rotation data --html replay.html --require-edge > replay.json
~~~

The pinned replay intentionally exits 1 after writing both reports. Omit --require-edge to produce reports alone. A changed, missing or malformed input exits 2. Use a fresh HTML filename. The ZIPs update over time. The program checks the monthly 1960–2025 data against the October 2026 vintage, so revisions can prevent an exact rerun. No raw market data is distributed. The study uses a separate drift-aware ledger with bills on unused cash, delayed positions and final liquidation. The hypothetical baskets have unknown internal turnover and implementation costs. The years have now been inspected. A new rule needs a separate prospective test.

The [matched allocation check](examples/Attribution.md) separates sector choice, cash timing and modeled costs. The historical difference still includes zero in both resampling ranges.

## Test the simulator

This is the monthly simulation core of Crucible, isolated from the private research archive. It tests a necessary property of a backtest. If only future returns change, past decisions, past results and the next position must stay the same.

[Open the offline timing report](examples/Timing%20report.html) after downloading this repository. The example shows why shuffling future returns can miss a full-history calculation, and why both checks miss an input with the wrong date.

## Reproduce locally

Use Python 3.12 in a fresh virtual environment. No account, download of market data or trading credentials are needed.

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python -m crucible.audit
```

Expected output

```json
{"comparisons": 150, "controls": 30, "detected": 30, "unchanged": 150}
```

## What is being tested

- Generate ten separate panels of 480 monthly observations. Fix five strategy configurations before running comparisons. The generator and all random seeds are in [audit.py](crucible/audit.py).
- At months 120, 240 and 360, jointly permute the order of all subsequent asset returns. This keeps the asset relationships within each month. Rates and the volatility indicator stay fixed.
- Compare raw target weights and net returns through each cutoff, plus holdings through the next period, exactly. A one-month lead can change the final decision before it changes the holdings. To test that case, the positive control feeds the same comparator a target equal to the next month’s EQ_US return while keeping returns and holdings fixed. The command exits with an error if the expected counts change.
- These are related software checks, not independent statistical trials. They do not establish future performance, exclude every form of lookahead, test data revisions or demonstrate a profitable strategy.

## What if the future is missing entirely?

A shuffle leaves the maximum return in the dataset unchanged. A rule that divides every target by the largest absolute return in the full sample can therefore pass the shuffle despite using future data. Run a separate check that cuts off the dataset instead.

```sh
python -m crucible.prefix
```

```json
{"comparisons": 150, "controls": 30, "detected": 30, "differences": [], "unchanged": 150}
```

The prefix check uses the same ten panels, five rules and three cutoffs. It drops **all** later rows from returns, rates and VIX. It compares targets, holdings, turnover, trading costs, financing, bill returns and net returns exactly through the last available month. The next holding is only tested by the original shuffle. The two tests exercise the same histories. Do not pool their counts as independent evidence.

As a positive control, a deliberately faulty rule uses the full-sample maximum after a large return is planted in the final month. It must fail at all 30 panel and cutoff combinations. A missed control or a change in any clean replay makes the command exit with an error. Each mismatch reports its panel seed, one-based rule number, cutoff and earliest changed field, month, asset if applicable and both values.

```python
from crucible.audit import fixed_rules, load_panel
from crucible.prefix import replay_prefixes

checks = replay_prefixes(load_panel(0), fixed_rules()[0], [120, 240])
print(checks[0])  # {'through': '1989-12-31', 'first_change': None}
```

Pass a deterministic `runner(panel, rule)` with the same outputs as `simulate` to check another rule. An input already carrying future information, a revision that predates the cutoff or a leak at an untested cutoff can still go unnoticed.

[Lucas Inglese describes full-sample normalization](https://www.linkedin.com/posts/lucas-inglese-75574817b_look-ahead-bias-is-one-of-the-easiest-mistakes-activity-7412439977940156416-pHGX). [Freqtrade compares a baseline against sliced runs](https://www.freqtrade.io/en/stable/lookahead-analysis/). This implementation uses fixed month-end cutoffs on synthetic data.

## Which mistakes can get through?

Run `python -m crucible.controls` for a side-by-side comparison, or add `--json` for each seed, cutoff and earliest prefix difference. Use `python -m crucible.controls --html timing.html` to generate a self-contained report at a new path. The report is only written if every control behaves as expected. These are intentionally constructed examples. Each fraction counts changed comparisons on ten panels at three cutoffs per panel.

| Decision or input | Shuffle future returns | Remove future rows |
| --- | ---: | ---: |
| Use a maximum calculated only through the current month | 0/30 | 0/30 |
| Use next month’s return | 30/30 | 30/30 |
| Divide by the largest move in the complete sample | 0/30 | 30/30 |
| Use next month’s volatility indicator | 0/30 | 30/30 |
| Use next month’s interest rate | 0/30 | 30/30 |
| Give next month’s data this month’s label before testing | 0/30 | 0/30 |

The first row is a clean control. For this test, the interest rate varies and an extreme return appears in the final month. The final row shows why a clean replay alone cannot establish when an observation became public. Both tests receive the same misdated history. [Edmen Wong’s timing experiments](https://www.linkedin.com/posts/edmen-wong_github-alphaquantproresearch-public-research-activity-7496629674639372288-m4uO) inspired the use of several distinct failure cases.

### Check a separate record of release times

```sh
python -m crucible.availability "examples/Release times.csv"
```

This synthetic example **intentionally exits 1**. Two observations arrived in time, the January sales figure arrived in February and the revision time is unknown. The same sales figure was available for the February decision. Supply one row per decision and fully qualified input field. Use the timestamp when that exact version could first be used, including any delivery lag. A period end date alone cannot establish this.

- Enter timestamps with seconds and a known UTC offset, such as `2025-01-31T16:00:00-05:00`. Up to six fractional digits are supported. Equality with the decision instant counts as available.
- Exit 0 means every supplied field was on time. Exit 1 reports late or blank availability times. Exit 2 means the input could not be checked, including duplicate field and decision pairs.
- This check depends on an independent, complete record. It cannot discover omitted rows or prove that supplied timestamps are correct. See [QuantConnect’s description of bar delivery time](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/time-modeling/periods).

## Accounting assumptions

A decision at the close of month t first earns a return during month t+2. Weights and returns are fractions. The engine charges one-way costs on absolute position changes and annual borrowing rates divided by twelve on gross exposure above 100%. An optional annual cash yield accrues on unallocated capital. No order or broker interface is present.

Dual momentum breaks ties by ascending ticker symbol so its choices stay within the requested count regardless of input order. When the EQ_US volatility cap is active, every decision month must have one finite VIX observation. An absent reading stops the simulation because silently treating it as a calm market can increase exposure.

The model caps each position at 50%, gross exposure at 150% and net exposure between −50% and 150%. A trading threshold can otherwise retain the old book while adding a new position. A test starts at three 50% positions and adds a 6% target while individual reductions are below the threshold. The implementation now projects back to the permitted book, measures costs on the adjusted trade and carries that book into the next comparison. Drawdown includes unit starting capital, so a first-period 20% loss is visible.

[Core tests](tests/test_core.py) cover accounting and timing. [Limit tests](tests/test_limits.py) cover risk bounds, invalid panels and the comparison itself. The timing controls use synthetic returns. The payroll audit uses public BLS data. The rotation study uses historical portfolios. There is no live performance record.
