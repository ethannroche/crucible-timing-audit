"""Re-run a monthly strategy using only data available through each cutoff."""
import json
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

from . import engine
from .audit import Panel, fixed_rules, load_panel, simulate


def _difference(full, partial, index):
    """Return the earliest unequal cell, breaking ties in pipeline order."""
    first = None
    first_row = len(index)
    for field in ("target", "held", "turnover", "cost", "financing", "bill", "returns"):
        a, b = full[field].iloc[:len(index)], partial[field]
        table = field in {"target", "held"}
        kind = pd.DataFrame if table else pd.Series
        if (not isinstance(a, kind) or not isinstance(b, kind)
                or not a.index.equals(index) or not b.index.equals(index)
                or (table and (not a.columns.is_unique or not len(a.columns)
                               or not a.columns.equals(b.columns)))):
            raise ValueError(f"missing or misaligned {field}")
        x, y = a.to_numpy(), b.to_numpy()
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError(f"nonfinite {field}")
        changed = np.flatnonzero(x != y)
        if changed.size:
            pos = int(changed[0])
            row, col = divmod(pos, len(a.columns) if table else 1)
            if row < first_row:
                first_row = row
                first = dict(date=index[row].date().isoformat(), field=field,
                             asset=str(a.columns[col]) if table else None,
                             full=float(x.flat[pos]), truncated=float(y.flat[pos]))
    return first


def replay_prefixes(panel: Panel, rule: dict, cutoffs: Sequence[int], *,
                    runner: Callable = simulate) -> list[dict]:
    """Each cutoff is the number of months to keep, including the decision month.

    The runner must be deterministic and return simulate()'s fields. It must
    use only the supplied panel and rule, without mutating them.
    """
    r = panel.returns
    if not isinstance(r, pd.DataFrame) or r.empty or not r.columns.is_unique:
        raise ValueError("expected a nonempty return panel with unique asset columns")
    idx = r.index
    if (not isinstance(idx, pd.DatetimeIndex) or not idx.is_unique
            or not idx.is_monotonic_increasing or not idx.is_month_end.all()
            or not np.all(np.diff(idx.to_period("M").asi8) == 1)):
        raise ValueError("expected unique contiguous month ends")
    if (not len(cutoffs) or any(type(k) is not int or not 0 < k < len(idx) for k in cutoffs)
            or len(set(cutoffs)) != len(cutoffs)):
        raise ValueError("provide distinct integer cutoffs inside the panel")
    if any(not isinstance(series, pd.Series) or not series.index.equals(idx)
           for series in (panel.y10, panel.vix)):
        raise ValueError("all panel inputs must share the same monthly index")

    full = runner(panel, rule)
    checks = []
    for k in cutoffs:
        short = Panel(panel.returns.iloc[:k].copy(), panel.y10.iloc[:k].copy(),
                      panel.vix.iloc[:k].copy())
        diff = _difference(full, runner(short, rule), idx[:k])
        checks.append(dict(through=idx[k-1].date().isoformat(), first_change=diff))
    return checks


def _leaky_normalization(panel, _rule):
    """Deliberately wrong. Scale every target by the full sample maximum."""
    r = panel.returns[["EQ_US"]]
    target = r / r.abs().max()
    return dict(engine.run(r, target, panel.y10), target=target)


def audit_prefixes():
    total = detected = controls = 0
    differences = []
    cuts = (120, 240, 360)
    rules = fixed_rules()
    for seed in range(10):
        panel = load_panel(seed)
        for number, g in enumerate(rules, 1):
            for result in replay_prefixes(panel, g, cuts):
                total += 1
                if result["first_change"] is not None:
                    differences.append(dict(seed=seed, rule=number, **result))

        # Isolate full-panel normalization. A final extreme changes the divisor
        # at every cutoff, even though shuffling future rows preserves it.
        r = panel.returns.copy()
        r.iloc[-1, r.columns.get_loc("EQ_US")] = 1.0
        control = Panel(r, panel.y10, panel.vix)
        for result in replay_prefixes(control, {}, cuts, runner=_leaky_normalization):
            difference = result["first_change"]
            controls += 1
            detected += int(difference is not None and difference["field"] == "target")
    return dict(comparisons=total, unchanged=total - len(differences), controls=controls,
                detected=detected, differences=differences)


def main():
    report = audit_prefixes()
    print(json.dumps(report, allow_nan=False, sort_keys=True))
    if not (report["comparisons"] == report["unchanged"] == 150
            and report["controls"] == report["detected"] == 30):
        raise SystemExit("Prefix checks or normalization controls failed")


if __name__ == "__main__":
    main()
