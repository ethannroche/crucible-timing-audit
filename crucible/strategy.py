"""Monthly trend and allocation rules. Each target uses data through that month."""
from __future__ import annotations

import copy
import random

import numpy as np
import pandas as pd

ALL_ASSETS = ["EQ_US", "UST10", "GOLD", "WTI", "FX_JPY", "FX_GBP", "FX_CHF", "FX_AUD", "FX_CAD", "FX_EUR"]
LOOKBACK_CHOICES = [2, 3, 6, 9, 12, 18]  # no 1-month lookback: source data is monthly-averaged

SPACE = {
    "signal": ["tsmom_sign", "tsmom_scaled", "sma", "dual_mom"],
    "top_k": [2, 3, 4],
    "sma_len": [6, 8, 10, 12],
    "allow_short": [True, False],
    "short_fx_only": [True, False],
    "vol_lb": [6, 12, 24, 36],
    "vol_target": (0.04, 0.15),
    "sizing": ["inv_vol", "equal"],
    "max_w": (0.15, 0.5),
    "vix_cap": [None, 20, 25, 30, 35],
    "vix_scale": (0.0, 0.75),
    "dd_brake": [None, 0.08, 0.12, 0.16],
    "dd_scale": (0.25, 0.75),
    "band": (0.0, 0.05),
}


def random_genome(rng: random.Random) -> dict:
    g = {
        "assets": sorted(rng.sample(ALL_ASSETS, rng.randint(3, len(ALL_ASSETS)))),
        "lookbacks": sorted(rng.sample(LOOKBACK_CHOICES, rng.randint(1, 3))),
    }
    for k, v in SPACE.items():
        g[k] = rng.choice(v) if isinstance(v, list) else round(rng.uniform(*v), 4)
    return g


def mutate(g: dict, rng: random.Random, rate: float = 0.3) -> dict:
    g = copy.deepcopy(g)
    if rng.random() < rate:
        a = set(g["assets"])
        x = rng.choice(ALL_ASSETS)
        if x in a and len(a) > 3:
            a.remove(x)
        else:
            a.add(x)
        g["assets"] = sorted(a)
    if rng.random() < rate:
        lb = set(g["lookbacks"])
        x = rng.choice(LOOKBACK_CHOICES)
        if x in lb and len(lb) > 1:
            lb.remove(x)
        elif len(lb) < 3:
            lb.add(x)
        g["lookbacks"] = sorted(lb)
    for k, v in SPACE.items():
        if rng.random() < rate:
            if isinstance(v, list):
                g[k] = rng.choice(v)
            else:
                lo, hi = v
                g[k] = round(min(hi, max(lo, g[k] + rng.gauss(0, (hi - lo) * 0.15))), 4)
    return g


def crossover(a: dict, b: dict, rng: random.Random) -> dict:
    return {k: copy.deepcopy(a[k] if rng.random() < 0.5 else b[k]) for k in a}


def _signal(prices: pd.DataFrame, rets: pd.DataFrame, g: dict) -> pd.DataFrame:
    if g["signal"] == "sma":
        sig = np.sign(prices / prices.rolling(g["sma_len"]).mean() - 1)
    elif g["signal"] == "dual_mom":
        # Antonacci dual momentum: hold the top_k assets by blended trailing return,
        # and only those whose own trailing return is positive (absolute filter).
        logr = np.log1p(rets)
        score = sum(np.expm1(logr.rolling(lb).sum()) for lb in g["lookbacks"]) / len(g["lookbacks"])
        # Average ranks can select too many or too few assets at the cutoff.
        # Break exact ties by symbol, independent of the input column order.
        rank = (score.sort_index(axis=1).rank(axis=1, ascending=False, method="first")
                .reindex(columns=score.columns))
        sig = ((rank <= g.get("top_k", 3)) & (score > 0)).astype(float).where(score.notna())
    else:
        parts = []
        vol = rets.rolling(max(12, g["vol_lb"]), min_periods=6).std()
        logr = np.log1p(rets)
        for lb in g["lookbacks"]:
            tr = np.expm1(logr.rolling(lb).sum())
            if g["signal"] == "tsmom_sign":
                parts.append(np.sign(tr))
            else:
                z = tr / (vol * np.sqrt(lb))
                parts.append(z.clip(-2, 2) / 2)
        sig = sum(parts) / len(parts)
    if not g["allow_short"]:
        sig = sig.clip(lower=0)
    elif g["short_fx_only"]:
        non_fx = [c for c in sig.columns if not c.startswith("FX_")]
        sig[non_fx] = sig[non_fx].clip(lower=0)
    return sig


def target_weights(rets: pd.DataFrame, vix: pd.Series, g: dict) -> pd.DataFrame:
    """Target weights decided at month-end t using data through t (no lookahead)."""
    cols = [c for c in g["assets"] if c in rets.columns]
    r = rets[cols]
    prices = (1 + r.fillna(0)).cumprod().where(r.notna())
    sig = _signal(prices, r, g)
    vol = r.rolling(g["vol_lb"], min_periods=max(6, g["vol_lb"] // 2)).std() * np.sqrt(12)
    if g["sizing"] == "inv_vol":
        raw = sig / vol.clip(lower=0.02)
    else:
        raw = sig.copy()
    raw = raw.where(r.notna() & vol.notna(), 0.0).fillna(0.0)

    # scale each month to the portfolio vol target using trailing covariance
    rv = r.fillna(0).values
    raw_v = raw.values
    out = np.zeros_like(raw_v)
    lb = g["vol_lb"]
    for i in range(len(r)):
        x = raw_v[i]
        if not x.any():
            continue
        lo = max(0, i - lb + 1)
        m = i - lo + 1
        if m < 6:
            continue
        blk = rv[lo : i + 1]
        dev = blk - blk.mean(axis=0)
        port = dev @ x  # portfolio deviations: x' cov x = var(dev @ x)
        pv = float(np.sqrt(max((port @ port) / (m - 1) * 12, 1e-12)))
        out[i] = x * (g["vol_target"] / pv)
    w = pd.DataFrame(out, index=r.index, columns=cols).clip(-g["max_w"], g["max_w"])

    if g["vix_cap"] is not None and "EQ_US" in w.columns:
        # A missing observation must not silently turn off an enabled cap.
        if not isinstance(vix, pd.Series) or not vix.index.is_unique:
            raise ValueError("VIX must have one observation per decision month")
        observed = vix.reindex(w.index).to_numpy(dtype=float, na_value=np.nan)
        if not np.isfinite(observed).all():
            raise ValueError("VIX must be finite for every decision month")
        hot = observed > g["vix_cap"]
        w.loc[hot, "EQ_US"] = w.loc[hot, "EQ_US"] * g["vix_scale"]
    return w
