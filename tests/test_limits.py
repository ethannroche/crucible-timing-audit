import numpy as np
import pandas as pd
import pytest

from crucible import engine, metrics
from crucible.audit import load_panel, compare


def test_recheck_gross_after_no_trade_band():
    p = load_panel()
    w = p.returns.iloc[:5, :4].copy()
    w.iloc[0] = [.5,.5,.5,0]
    w.iloc[1:] = [.48,.48,.48,.06]
    out = engine.run(w * 0, w, p.y10.iloc[:5], band=.05)
    assert out["held"].abs().sum(axis=1).max() == pytest.approx(1.50)
    assert out["turnover"].iloc[3] == pytest.approx(.12 / 1.04)
    assert out["cost"].iloc[3] > 0


def test_first_period_drawdown_uses_starting_capital():
    assert metrics.max_drawdown(pd.Series([-.2,.1])) == pytest.approx(-.2)
    assert metrics.max_drawdown(pd.Series([.1,-.1])) == pytest.approx(-.1)


@pytest.mark.parametrize("fault", ["duplicate","gap","nonfinite","unsorted","misaligned","scale"])
def test_no_silent_repair(fault):
    p = load_panel()
    w = p.returns.copy()
    r, rate = p.returns, p.y10
    if fault == "duplicate":
        w.index = [w.index[0], *w.index[:-1]]
    if fault == "gap":
        w = w.drop(w.index[1])
    if fault == "nonfinite":
        r.iloc[10, 1] = np.inf
    if fault == "unsorted":
        w = w.iloc[::-1]
    if fault == "misaligned":
        rate = rate.iloc[1:]
    with pytest.raises(ValueError):
        engine.run(r, w, rate, dd_scale=1.01 if fault == "scale" else .7)


def test_comparator_rejects_shifted_returns_and_next_position():
    p = load_panel()
    base = {"returns":p.returns.iloc[:,0], "held":p.returns}
    future = p.returns.copy()
    future.iloc[120,0] += .01
    assert not compare(base, {**base,"held":future}, 120)
    assert not compare(base, {**base,"returns":base["returns"].shift(-1)},120)
    assert compare(base,{**base,"returns":future.iloc[:,0]},120)


def test_threshold_compares_to_last_feasible_position():
    p = load_panel()
    w = p.returns.iloc[:5, :4].copy()
    w.iloc[0] = [.5, .5, .5, 0]
    w.iloc[1] = [.48, .48, .48, .06]
    w.iloc[2:] = [.44, .44, .44, .06]
    held = engine.run(w * 0, w, p.y10.iloc[:5], band=.05)["held"]
    np.testing.assert_allclose(held.iloc[3], held.iloc[4])


def test_seeded_bands_respect_all_limits():
    p = load_panel()
    w = p.returns * 13
    for band in (.02, .05, .12, .2):
        x = engine.apply_band(engine.enforce_limits(w), band)
        assert x.abs().max().max() <= .5 + 1e-12
        assert x.abs().sum(axis=1).max() <= 1.5 + 1e-12
        assert x.sum(axis=1).min() >= -.5 - 1e-12
