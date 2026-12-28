"""An offline, fully funded replay of an industry momentum rule.

All inputs are monthly total returns (decimals once parsed). No broker or downloads.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd

from . import engine, metrics, strategy

COLUMNS = ("NoDur", "Durbl", "Manuf", "Enrgy", "HiTec", "Telcm", "Shops", "Hlth", "Utils", "Other")
DATES = pd.date_range("1960-01-31", "2025-12-31", freq="ME")
PINS = {
    "10_Industry_Portfolios_CSV.zip": "02b2a2b13d4b060c3782fb06e4fe2b6cecf4e6186fd0c969639ac39a31bf3562",
    "F-F_Research_Data_Factors_CSV.zip": "1b231c3a3e743143d13bdb8f0023a1f29e55a44ca0651378df5c829676b1d440",
}
PERIODS = ((1962, 1999), (2000, 2010), (2011, 2025), (2011, 2015), (2016, 2020), (2021, 2025))
SIGNAL = dict(signal="dual_mom", lookbacks=[6, 12], allow_short=False, top_k=3)
DELAY = 1 + engine.EXEC_LAG
FEES = (5, 20, 50)


def panel(path, columns, digest):
    """Require the first monthly block of exactly the specified series and date span."""
    with zipfile.ZipFile(path) as z:
        if len(z.filelist) != 1 or z.filelist[0].file_size > 10_000_000:
            raise ValueError("Unexpected research archive")
        lines = z.read(z.filelist[0]).decode("latin1").splitlines()
    header = None
    rows = []
    for line in lines:
        if re.match(r"^\d{6},", line):
            if header != ("", *columns):
                raise ValueError("Wrong monthly columns")
            if "196001" <= line[:6] <= "202512":
                rows.append([cell.strip() for cell in line.split(",")])
        elif rows:
            break
        elif line.startswith(","):
            header = tuple(c.strip() for c in line.split(","))
    if [r[0] for r in rows] != DATES.strftime("%Y%m").tolist():
        raise ValueError("Missing or unordered month in research panel")
    normalized = "".join(",".join(r)+"\n" for r in rows).encode("ascii")
    if hashlib.sha256(normalized).hexdigest() != digest:
        raise ValueError("Historical panel differs from pinned observations. Check the vintage.")
    values = np.array([r[1:] for r in rows], dtype=float)
    if not np.isfinite(values).all() or np.isin(values, [-99.99, -999]).any():
        raise ValueError("Missing industry or factor return")
    return pd.DataFrame(values/100, columns=columns, index=DATES)


def read_inputs(directory: Path):
    industries, factors = PINS
    r = panel(directory/industries, COLUMNS, PINS[industries])
    f = panel(directory/factors, ("Mkt-RF", "SMB", "HML", "RF"), PINS[factors])
    return r, f["RF"], f["Mkt-RF"]+f["RF"]


def incumbents(scores, hurdle):
    """Retain through fifth place. New entries must rank in the top three."""
    if not scores.index.equals(hurdle.index) or not scores.columns.is_unique:
        raise ValueError("Invalid hurdle or asset labels")
    book = pd.DataFrame(0., index=scores.index, columns=scores.columns)
    held = set()
    for i, row in enumerate(scores.itertuples(index=False, name=None)):
        if not np.isfinite(row).all() or not np.isfinite(hurdle.iloc[i]):
            if i >= 11:
                raise ValueError("Missing score after warmup")
            continue
        ranked = sorted(range(len(row)), key=lambda k: (-row[k], scores.columns[k]))
        keep = [k for k in ranked[:5] if k in held and row[k] > hurdle.iloc[i]]
        entries = [k for k in ranked[:3] if k not in held and row[k] > hurdle.iloc[i]]
        held = set((keep+entries)[:3])
        if held:
            book.iloc[i, sorted(held)] = 1/3
    return book


def targets(r, bills):
    if (not r.index.equals(bills.index) or not r.index.is_month_end.all() or
            not np.all(np.diff(r.index.to_period("M").asi8) == 1) or
            not r.columns.is_unique or len(r.columns) < 3 or
            not np.isfinite(r).all().all() or not np.isfinite(bills).all() or
            (r <= -1).any().any() or (bills <= -1).any()):
        raise ValueError("Expected complete contiguous returns above -100%")
    def blend(x):
        return sum(np.expm1(np.log1p(x).rolling(n).sum()) for n in SIGNAL["lookbacks"])/2
    held = incumbents(blend(r), blend(bills))
    flat = pd.DataFrame(1/r.shape[1], columns=r.columns, index=r.index)
    raw = strategy._signal((1+r).cumprod(), r, SIGNAL).fillna(0.)/3
    return {"reference": raw, "buffer": held, "core": .6*flat+.4*held, "equal": flat}


@dataclass(frozen=True)
class Ledger:
    net: pd.Series
    traded: np.ndarray
    costs: np.ndarray
    risk: np.ndarray


def funded_path(r, bills, weights, bps, annual_drag=.001):
    """Input weights are already lagged. Solve trades and costs in opening NAV units.

    Before a trade, prev is the drifted risky book as a share of net wealth.
    After fee f the funded target is (1-f)*w. The fee is charged on actual trades.
    """
    if (not 0 <= bps <= 1000 or not 0 <= annual_drag <= .10 or len(r) == 0 or
            not weights.index.equals(r.index) or not weights.columns.equals(r.columns) or
            not r.index.equals(bills.index)):
        raise ValueError("Unaligned book or invalid cost")
    w, returns, cash = weights.to_numpy(), r.to_numpy(), bills.to_numpy()
    exposure = w.sum(axis=1)
    if (not np.isfinite(w).all() or w.min() < 0 or w.max() > engine.MAX_ABS_WEIGHT or
            exposure.max() > 1+1e-12 or not np.isfinite(returns).all() or
            not np.isfinite(cash).all() or min(returns.min(), cash.min()) <= -1):
        raise ValueError("Only finite long-only, fully funded weights and returns above -100%")
    net, traded, costs = np.empty((3, len(w)))
    prev = np.zeros(w.shape[1])
    rate = bps/10_000
    for i, target in enumerate(w):
        fee = 0.
        for _ in range(24):
            trade = np.abs((1-fee)*target-prev).sum()
            new_fee = trade*rate
            if abs(fee-new_fee) < 1e-14:
                fee = new_fee
                break
            fee = new_fee
        else:
            raise ArithmeticError("Fee did not converge")
        post = (1-fee)*target
        ending = post*(1+returns[i])*(1-annual_drag/12)
        cash_end = (1-fee)*max(0., 1-exposure[i])*(1+cash[i])
        close = cash_end+ending.sum()
        costs[i] = fee + float((post*(1+returns[i])).sum())*annual_drag/12
        if i == len(w)-1:
            trade += ending.sum()
            costs[i] += ending.sum()*rate
            close -= ending.sum()*rate
        net[i], traded[i] = close-1, trade
        prev = ending/close
    return Ledger(pd.Series(net, index=r.index), traded, costs, exposure)


def describe(book, bills):
    r = book.net
    years = (1+r).groupby(r.index.year).prod()-1
    growth = (1+r).prod()**(12/len(r))-1
    return dict(cagr_pct=round(float(growth*100), 6),
                excess_sharpe=round(metrics.sharpe_ratio(r, ppy=12, rf=bills), 6),
                volatility_pct=round(float(r.std()*np.sqrt(12)*100), 6),
                drawdown_pct=round(metrics.max_drawdown(r)*100, 6),
                traded_per_year=round(float(book.traded.mean()*12), 6),
                annual_mean_charges_pct=round(float(book.costs.mean()*1200), 6),
                average_risky_pct=round(float(book.risk.mean()*100), 6),
                losing_months=int((r<0).sum()),
                years={str(k): round(float(v*100), 5) for k, v in years.items()})


def paired(a, b):
    """Percentile range of CAGR differences for matched circular 12-month blocks."""
    if len(a) % 12 or not a.index.equals(b.index):
        raise ValueError("Comparison needs matched whole years")
    n = len(a)
    starts = np.random.default_rng(4801).integers(n, size=(5000, n//12, 1))
    indices = ((starts+np.arange(12)) % n).reshape(5000, n)
    def growth(r):
        return np.expm1(np.log1p(r.to_numpy())[indices].mean(axis=1)*12)
    return [round(float(v), 5) for v in np.percentile(100*(growth(a)-growth(b)), [2.5, 97.5])]


def execution_targets(r, bills):
    """A decision made at t is held for the return labeled t + 2."""
    return {name: w.shift(DELAY, fill_value=0.) for name, w in targets(r, bills).items()}


def run(r, bills, market):
    if (not r.index.equals(DATES) or not market.index.equals(r.index)
            or not np.isfinite(market).all() or (market <= -1).any()):
        raise ValueError("Complete dated benchmark required")
    delayed = execution_targets(r, bills)
    windows = {}
    for lo, hi in PERIODS:
        part = r.loc[str(lo):str(hi)]
        ids = part.index
        cash = bills.loc[ids]
        zero = np.zeros(len(ids))
        window = {}
        for bps in (FEES if (lo, hi) == (2011, 2025) else (20,)):
            paths = {k: funded_path(part, cash, v.loc[ids], bps) for k, v in delayed.items()}
            paths["bills"] = Ledger(cash, zero, zero, zero)
            paths["market"] = Ledger(market.loc[ids], zero, zero, np.ones_like(zero))
            window[str(bps)] = {k: describe(v, cash) for k, v in paths.items()}
            if (lo, hi, bps) == (2011, 2025, 20):
                bounds = {k: paired(paths["core"].net, paths[k].net) for k in ("reference","equal","market")}
        windows[f"{lo}-{hi}"] = window
    focus = windows["2011-2025"]
    rules = {}
    for cost in ("20", "50"):
        row = focus[cost]
        rules[cost] = {k: row["core"]["cagr_pct"] > row[k]["cagr_pct"] for k in ("bills","reference","equal","market")}
        rules[cost]["positive"] = row["core"]["cagr_pct"] > 0
    rules["lower_bounds"] = {k: bounds[k][0] > 0 for k in ("equal","market")}
    return dict(panel_sha256=PINS, delay=DELAY, periods=windows, difference_bounds_pp=bounds,
                criteria=rules, qualifies=all(all(v.values()) for v in rules.values()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="directory containing the two downloaded French ZIPs")
    cli.add_argument("--html", type=Path, help="also create a standalone report at a new path")
    cli.add_argument("--require-edge", action="store_true",
                     help="exit 1 after reporting if the strategy fails any protocol criterion")
    args = cli.parse_args()
    try:
        summary = run(*read_inputs(args.directory))
        if args.html:
            from .rotationreport import render
            page = render(summary)
            with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(page)
        print(json.dumps(summary, indent=2, allow_nan=False))
        if args.require_edge and not summary["qualifies"]:
            raise SystemExit(1)
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
