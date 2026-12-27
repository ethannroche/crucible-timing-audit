import random

import numpy as np
import pandas as pd
import pytest

from crucible import engine, metrics, strategy
from crucible import audit as judge
from crucible import audit as data




@pytest.fixture(scope="module")
def panel():
    return data.load_panel()


def test_no_lookahead(panel):
    """Scrambling the future must not change any decision made before it."""
    rng = random.Random(7)
    cut = pd.Timestamp("2000-12-31")
    for _ in range(5):
        g = strategy.random_genome(rng)
        base = judge.simulate(panel, g)
        r2 = panel.returns.copy()
        fut = r2.index > cut
        r2.loc[fut] = r2.loc[fut].sample(frac=1.0, random_state=1).values
        p2 = data.Panel(r2, panel.y10, panel.vix)
        alt = judge.simulate(p2, g)
        # returns up to and including the cut month must be identical
        pd.testing.assert_series_equal(base["returns"].loc[:cut], alt["returns"].loc[:cut])
        # held weights for the first month after the cut were decided before the cut
        nxt = base["held"].index[base["held"].index > cut][0]
        pd.testing.assert_series_equal(base["held"].loc[nxt], alt["held"].loc[nxt])


def test_execution_lag(panel):
    w = pd.DataFrame(0.0, index=panel.returns.index, columns=["EQ_US"])
    t = pd.Timestamp("1990-06-30")
    w.loc[t:, "EQ_US"] = 0.4
    sim = engine.run(panel.returns, w, panel.y10)
    held = sim["held"]["EQ_US"]
    i = held.index.get_loc(t)
    assert held.iloc[i] == 0 and held.iloc[i + 1] == 0 and held.iloc[i + 2] == pytest.approx(0.4)


def test_hard_limits():
    idx = pd.date_range("2000-01-31", periods=3, freq="ME")
    w = pd.DataFrame({"EQ_US": [3.0, -2.0, 0.4], "UST10": [3.0, -2.0, 0.4], "GOLD": [3.0, -2.0, 0.4],
                      "WTI": [3.0, -2.0, 0.4]}, index=idx)
    out = engine.enforce_limits(w)
    assert (out.abs() <= engine.MAX_ABS_WEIGHT + 1e-9).all().all()
    assert (out.abs().sum(axis=1) <= engine.MAX_GROSS + 1e-9).all()
    assert (out.sum(axis=1) <= engine.MAX_NET_LONG + 1e-9).all()
    assert (out.sum(axis=1) >= engine.MAX_NET_SHORT - 1e-9).all()


def test_costs_charged(panel):
    idx = panel.returns.index
    w = pd.DataFrame({"EQ_US": np.tile([0.4, -0.4], len(idx) // 2 + 1)[: len(idx)]}, index=idx)
    sim = engine.run(panel.returns, w, panel.y10)
    assert sim["cost"].sum() > 0
    assert sim["turnover"].iloc[10:].mean() == pytest.approx(0.8, rel=0.01)


def test_band_reduces_trading(panel):
    rng = random.Random(3)
    g = strategy.random_genome(rng)
    tw = strategy.target_weights(panel.returns, panel.vix, g)
    a = engine.run(panel.returns, tw, panel.y10, band=0.0)
    b = engine.run(panel.returns, tw, panel.y10, band=0.05)
    assert b["turnover"].sum() <= a["turnover"].sum()


def test_dsr_penalises_trials():
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.008, 0.03, 240))
    one = metrics.deflated_sharpe(r, 1, 0.01)["dsr"]
    many = metrics.deflated_sharpe(r, 1000, 0.01)["dsr"]
    assert many < one
