"""Performance metrics and the Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

EULER_GAMMA = 0.5772156649015329


def max_drawdown(r: pd.Series) -> float:
    eq = (1 + r.fillna(0)).cumprod()
    return float((eq / eq.cummax().clip(lower=1.0) - 1).min()) if len(eq) else 0.0


def excess(r: pd.Series, rf: pd.Series | float | None) -> pd.Series:
    """r minus the per-period risk-free return (the bill the engine credits to idle cash).
    rf None or missing dates count as 0."""
    if rf is None:
        return r
    if isinstance(rf, (int, float)):
        return r - float(rf)
    return r - rf.reindex(r.index).fillna(0.0)


def sharpe_ratio(r: pd.Series, ppy: int, rf: pd.Series | float | None = None) -> float:
    """Annualised Sharpe of r in excess of rf (per-period); 0 for a series with no variation."""
    x = excess(r.dropna(), rf)
    if len(x) < 2:
        return 0.0
    sd = float(x.std(ddof=1))
    # a flat book's excess is exactly 0 up to float noise: treat sub-1e-12 dispersion as none
    return float(x.mean() / sd * math.sqrt(ppy)) if sd > 1e-12 else 0.0


def summary(r: pd.Series, turnover: pd.Series | None = None, ppy: int = 12, rf: pd.Series | float | None = None) -> dict:
    """Performance summary. `sharpe` is on r in excess of rf (the per-period bill, crucible.engine
    run()["bill"]); with rf None it is the total-return Sharpe as before. CAGR, vol, drawdown and
    every other figure stay on total return. `sharpe_total` is always the total-return Sharpe."""
    r = r.dropna()
    if len(r) < 6:
        return {"months": len(r)}
    n = len(r)
    cagr = float((1 + r).prod() ** (ppy / n) - 1)
    vol = float(r.std(ddof=1) * math.sqrt(ppy))
    sharpe_total = float(r.mean() / r.std(ddof=1) * math.sqrt(ppy)) if r.std() > 0 else 0.0
    sharpe = sharpe_ratio(r, ppy, rf) if rf is not None else sharpe_total
    wins, losses = r[r > 0], r[r < 0]
    out = {
        "months": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sharpe_total": sharpe_total,
        "max_dd": max_drawdown(r),
        "worst_period": float(r.min()),
        "best_period": float(r.max()),
        "worst_month": float(r.min()) if ppy == 12 else float(((1 + r).resample("ME").prod() - 1).min()),
        "win_rate": float((r > 0).mean()),
        "avg_win": float(wins.mean()) if len(wins) else 0.0,
        "avg_loss": float(losses.mean()) if len(losses) else 0.0,
        "profit_factor": float(wins.sum() / -losses.sum()) if len(losses) and losses.sum() < 0 else float("inf"),
        "skew": float(stats.skew(r)),
        "kurt": float(stats.kurtosis(r, fisher=False)),
    }
    out["calmar"] = cagr / abs(out["max_dd"]) if out["max_dd"] < 0 else float("inf")
    if turnover is not None:
        out["turnover_yr"] = float(turnover.loc[r.index].mean() * ppy)
    return out


def probabilistic_sharpe(sr: float, sr0: float, n: int, skew: float, kurt: float) -> float:
    """PSR on per-period Sharpe. kurt is non-excess (normal = 3)."""
    denom = math.sqrt(max(1e-12, 1 - skew * sr + (kurt - 1) / 4 * sr * sr))
    return float(stats.norm.cdf((sr - sr0) * math.sqrt(n - 1) / denom))


def expected_max_sharpe(n_trials: int, var_sr: float) -> float:
    """Expected maximum per-period Sharpe among n_trials unskilled strategies."""
    if n_trials <= 1:
        return 0.0
    z1 = stats.norm.ppf(1 - 1.0 / n_trials)
    z2 = stats.norm.ppf(1 - 1.0 / (n_trials * math.e))
    return math.sqrt(var_sr) * ((1 - EULER_GAMMA) * z1 + EULER_GAMMA * z2)


def deflated_sharpe(r: pd.Series, n_trials: int, var_sr_trials: float) -> dict:
    """DSR: probability the true Sharpe > 0 after accounting for n_trials tried.

    var_sr_trials: variance of the *per-period* Sharpe ratios across all trials.
    """
    r = r.dropna()
    n = len(r)
    sr = float(r.mean() / r.std(ddof=1))
    sr0 = expected_max_sharpe(n_trials, var_sr_trials)
    return {
        "sr_monthly": sr,
        "sr0_monthly": sr0,
        "n_trials": n_trials,
        "dsr": probabilistic_sharpe(sr, sr0, n, float(stats.skew(r)), float(stats.kurtosis(r, fisher=False))),
        "psr_vs_zero": probabilistic_sharpe(sr, 0.0, n, float(stats.skew(r)), float(stats.kurtosis(r, fisher=False))),
    }
