# Crucible | Can tomorrow change yesterday’s decisions?

This is the monthly simulation core of Crucible, isolated from the private research archive. It tests a necessary property of a backtest. If only future returns change, past results and the next position must stay the same.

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
- Compare all net returns through each cutoff and holdings through the next period, exactly. In parallel, deliberately shift one return series one month early. That control must change at the cutoff. The command exits with an error if the expected counts change.
- These are related software checks, not independent statistical trials. They do not establish future performance, exclude every form of lookahead, test data revisions or demonstrate a profitable strategy.

## Accounting assumptions

A decision at the close of month t first earns a return during month t+2. Weights and returns are fractions. The engine charges one-way costs on absolute position changes and annual borrowing rates divided by twelve on gross exposure above 100%. An optional annual cash yield accrues on unallocated capital. No order or broker interface is present.

The model caps each position at 50%, gross exposure at 150% and net exposure between −50% and 150%. A trading threshold can otherwise retain the old book while adding a new position. A test starts at three 50% positions and adds a 6% target while individual reductions are below the threshold. The implementation now projects back to the permitted book, measures costs on the adjusted trade and carries that book into the next comparison. Drawdown includes unit starting capital, so a first-period 20% loss is visible.

[Core tests](tests/test_core.py) cover accounting and timing. [Limit tests](tests/test_limits.py) cover risk bounds, invalid panels and the comparison itself. Results are synthetic. There is no live record or claim about returns.
