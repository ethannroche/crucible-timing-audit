"""Backtest engine with execution lag, costs, financing and hard risk limits.

Hard limits live HERE, outside every strategy, so no genome can override them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# One-way modeled trading costs in basis points of traded notional.
COST_BPS = {"EQ_US": 10, "UST10": 6, "GOLD": 20, "WTI": 30}
FX_COST_BPS = 10
DEFAULT_COST_BPS = 20

# Hard limits (not part of any genome)
MAX_ABS_WEIGHT = 0.5
MAX_GROSS = 1.5
MAX_NET_LONG = 1.5
MAX_NET_SHORT = -0.5
EXEC_LAG = 1  # periods between decision and first period the weights earn returns


def enforce_limits(w: pd.DataFrame) -> pd.DataFrame:
    w = w.clip(-MAX_ABS_WEIGHT, MAX_ABS_WEIGHT)
    gross = w.abs().sum(axis=1)
    scale = (MAX_GROSS / gross).clip(upper=1.0).fillna(1.0)
    w = w.mul(scale, axis=0)
    net = w.sum(axis=1)
    over = (net > MAX_NET_LONG)
    w.loc[over] = w.loc[over].mul(MAX_NET_LONG / net[over], axis=0)
    under = (net < MAX_NET_SHORT)
    w.loc[under] = w.loc[under].mul(MAX_NET_SHORT / net[under], axis=0)
    return w


def apply_band(w: pd.DataFrame, band: float) -> pd.DataFrame:
    """Only trade an asset when the target moved more than `band` from the held weight."""
    if band <= 0:
        return w
    out = w.copy()
    v = w.values
    held = np.zeros(v.shape[1])
    res = np.zeros(v.shape, dtype=float)
    for i in range(len(v)):
        move = np.abs(v[i] - held) > band
        held = np.where(move, v[i], held)
        # Remember the feasible book for the next threshold comparison.
        gross, net = float(np.abs(held).sum()), float(held.sum())
        factor = min(1., MAX_GROSS / gross) if gross else 1.
        if net > MAX_NET_LONG:
            factor = min(factor, MAX_NET_LONG / net)
        if net < MAX_NET_SHORT:
            factor = min(factor, MAX_NET_SHORT / net)
        held = held * factor
        res[i] = held
    out.loc[:, :] = res
    return out


def run(rets: pd.DataFrame, target: pd.DataFrame, y10: pd.Series,
        band: float = 0.0, dd_brake: float | None = None, dd_scale: float = 1.0,
        cash: pd.Series | None = None) -> dict:
    """Monthly only. A target at close t first earns a return during t+2.

    Inputs are decimal returns and annual rates. Require complete observations
    so the simulator never books a missing return as a flat market.
    """
    if not (0 <= band <= 1 and 0 <= dd_scale <= 1 and
            (dd_brake is None or 0 < dd_brake <= 1)):
        raise ValueError("invalid band or drawdown parameters")
    idx = target.index
    if (target.empty or not isinstance(idx, pd.DatetimeIndex) or not idx.is_unique
            or not idx.is_monotonic_increasing or not idx.is_month_end.all()
            or not np.all(np.diff(idx.to_period("M").asi8) == 1)
            or not target.columns.is_unique or not rets.columns.is_unique
            or not target.columns.isin(rets.columns).all()):
        raise ValueError("expected unique contiguous month ends and asset columns")
    ppy = 12
    cols = list(target.columns)
    for series in (target, rets, y10, cash):
        if series is not None and (not series.index.equals(idx) or
                                   not np.isfinite(series.to_numpy(dtype=float)).all()):
            raise ValueError("all inputs must be finite and aligned")
    r = rets[cols].astype(float)
    tgt = enforce_limits(target.astype(float))
    # Independent no-trade thresholds can keep old positions alongside new
    # ones. Project back into the feasible set before booking trades and costs.
    if band:
        tgt = enforce_limits(apply_band(tgt, band))
    held = tgt.shift(1 + EXEC_LAG).fillna(0.0)
    rates = [FX_COST_BPS if c.startswith("FX_") else COST_BPS.get(c, DEFAULT_COST_BPS) for c in cols]
    costs = pd.Series(np.array(rates) / 1e4, index=cols)
    turnover_by_asset = held.diff().abs().fillna(held.abs())
    cost = (turnover_by_asset * costs).sum(axis=1)
    gross = held.abs().sum(axis=1)
    financing = (gross - 1.0).clip(lower=0) * y10 / ppy
    r_earned = r
    cash_v = cash.to_numpy() if cash is not None else None
    if dd_brake is None:
        pnl = (held * r_earned).sum(axis=1) - cost - financing
        if cash_v is not None:
            # uninvested capital earns the bill rate (only panels that carry one)
            idle = (1.0 - gross).clip(lower=0.0)
            pnl = pnl + idle * cash_v / ppy
    else:
        # Drawdown brake: decided from realised equity through period t-1, applied in period t to
        # the GROSS EXPOSURE (held weights scaled by dd_scale while braked), before costs. Cutting
        # the book and restoring it are trades: turnover is the change in the braked weights and
        # costs are charged on that traded notional; financing and idle cash follow the braked
        # gross.
        hv = held.values
        rv = r_earned.values
        cv = costs.values
        yv = y10.values
        n = len(hv)
        out = np.zeros(n)
        h_out = np.zeros_like(hv)
        to_out = np.zeros_like(hv)
        cost_out = np.zeros(n)
        fin_out = np.zeros(n)
        eq = 1.0
        peak = 1.0
        braked = False
        prev = np.zeros(hv.shape[1])
        for i in range(n):
            h = hv[i] * (dd_scale if braked else 1.0)
            to = np.abs(h - prev)
            c = to * cv
            g = float(np.abs(h).sum())
            fin = max(g - 1.0, 0.0) * yv[i] / ppy
            p = float(h @ rv[i]) - float(c.sum()) - fin
            if cash_v is not None:
                p += max(1.0 - g, 0.0) * cash_v[i] / ppy
            out[i] = p
            h_out[i], to_out[i], cost_out[i], fin_out[i] = h, to, c.sum(), fin
            eq *= 1 + p
            peak = max(peak, eq)
            braked = (eq / peak - 1) < -dd_brake
            prev = h
        pnl = pd.Series(out, index=held.index)
        held = pd.DataFrame(h_out, index=held.index, columns=cols)
        turnover_by_asset = pd.DataFrame(to_out, index=held.index, columns=cols)
        cost = pd.Series(cost_out, index=held.index)
        financing = pd.Series(fin_out, index=held.index)

    # Match the cash series credited to idle capital.
    bill = pd.Series(cash_v / ppy if cash_v is not None else 0.0, index=held.index, dtype=float)

    return {
        "returns": pnl,
        "bill": bill,
        "held": held,
        "turnover": turnover_by_asset.sum(axis=1),
        "cost": cost,
        "financing": financing,
    }
