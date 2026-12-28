import random

import numpy as np
import pandas as pd
import pytest

from crucible import audit, engine, metrics, prefix, strategy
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
    base = {"returns": p.returns.iloc[:, 0], "held": p.returns, "target": p.returns}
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


def test_comparator_checks_raw_target_before_limits_and_delay():
    p = load_panel()
    base = {"returns": p.returns.iloc[:, 0], "target": p.returns, "held": p.returns}
    altered = p.returns.copy()
    altered.iloc[119, 0] += .01
    assert compare(base, {**base, "target": altered}, 119)
    assert not compare(base, {**base, "target": altered}, 120)


def _sample():
    return audit.load_panel(), strategy.random_genome(random.Random(7))


def test_unchanged_history_on_all_paths():
    panel, rule = _sample()
    checks = prefix.replay_prefixes(panel, rule, [120, 240, 360])
    assert [c["through"] for c in checks] == ["1989-12-31", "1999-12-31", "2009-12-31"]
    assert all(c["first_change"] is None for c in checks)


def test_max_normalization_evades_shuffle_but_changes_prefix():
    panel, rule = _sample()
    panel.returns.iloc[-1, 0] = .9
    rev = panel.returns.copy()
    rev.iloc[120:] = rev.iloc[120:].to_numpy()[::-1].copy()
    other = audit.Panel(rev, panel.y10, panel.vix)

    bad = prefix._leaky_normalization
    assert audit.compare(bad(panel, rule), bad(other, rule), 120)
    [result] = prefix.replay_prefixes(panel, rule, [120], runner=bad)
    d = result["first_change"]
    assert (d["field"], d["date"], d["asset"]) == ("target", "1980-01-31", "EQ_US")
    assert d["full"] == pytest.approx(panel.returns.iloc[0, 0] / .9)
    assert d["truncated"] != d["full"]


@pytest.mark.parametrize("key", ["vix", "y10"])
def test_auxiliary_inputs_truncated_and_first_change_is_chronological(key):
    panel, rule = _sample()
    getattr(panel, key).iloc[-1] = 100
    lengths = []

    def bad(p, g):
        lengths.append((len(p.returns), len(p.vix), len(p.y10)))
        result = audit.simulate(p, g)
        if getattr(p, key).iloc[-1] == 100:
            result["target"].iloc[40, 0] += .1
            result["financing"].iloc[30] += .01
        return result

    [result] = prefix.replay_prefixes(panel, rule, [120], runner=bad)
    assert lengths == [(480, 480, 480), (120, 120, 120)]
    d = result["first_change"]
    assert (d["field"], d["date"], d["asset"]) == ("financing", "1982-07-31", None)


@pytest.mark.parametrize("cuts", [[], [0], [480], [-1], [120, 120], [True], [4.5]])
def test_nonempty_distinct_interior_cutoffs(cuts):
    with pytest.raises(ValueError, match="cutoff"):
        prefix.replay_prefixes(*_sample(), cuts)


@pytest.mark.parametrize("fault", ["nonfinite", "dates", "columns"])
def test_missing_or_misaligned_output_does_not_pass(fault):
    def broken(p, g):
        result = audit.simulate(p, g)
        if len(p.returns) == 120:
            if fault == "nonfinite":
                result["returns"].iloc[-1] = np.nan
            elif fault == "dates":
                result["held"] = result["held"].iloc[::-1]
            else:
                result["target"] = result["target"].iloc[:, ::-1]
        return result

    with pytest.raises(ValueError):
        prefix.replay_prefixes(*_sample(), [120], runner=broken)


def test_command_fails_on_one_missed_positive_control(monkeypatch, capsys):
    monkeypatch.setattr(prefix, "audit_prefixes", lambda: {
        "comparisons": 150, "unchanged": 150, "controls": 30, "detected": 29,
        "differences": [],
    })
    with pytest.raises(SystemExit, match="normalization controls"):
        prefix.main()
    assert '"detected": 29' in capsys.readouterr().out


@pytest.mark.parametrize("fault", ["duplicate", "gap", "unsorted", "not_month_end", "daily"])
def test_prefix_custom_runner_cannot_bypass_monthly_validation(fault):
    panel, rule = _sample()
    idx = panel.returns.index
    if fault == "duplicate":
        idx = idx[:1].append(idx[:-1])
    elif fault == "gap":
        idx = idx[:-1].append(pd.DatetimeIndex([idx[-1] + pd.offsets.MonthEnd(1)]))
    elif fault == "unsorted":
        idx = idx[::-1]
    elif fault == "not_month_end":
        idx = idx - pd.Timedelta(days=1)
    else:
        idx = pd.date_range("2000-01-01", periods=len(idx))
    for series in (panel.returns, panel.vix, panel.y10):
        series.index = idx
    with pytest.raises(ValueError, match="month ends"):
        prefix.replay_prefixes(panel, rule, [120], runner=lambda *_: pytest.fail("ran"))
