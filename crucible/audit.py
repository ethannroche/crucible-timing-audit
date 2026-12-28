"""Change future data, replay paper decisions and test a deliberately faulty control."""
from dataclasses import dataclass
import json
import random
import numpy as np
import pandas as pd

from . import engine, strategy


@dataclass(frozen=True)
class Panel:
    returns: pd.DataFrame
    y10: pd.Series
    vix: pd.Series


def load_panel(seed: int = 0) -> Panel:
    rng = np.random.default_rng(seed)
    index = pd.date_range("1980-01-31", periods=480, freq="ME")
    shocks = rng.normal(0, .035, (len(index), len(strategy.ALL_ASSETS)))
    returns = pd.DataFrame(shocks, columns=strategy.ALL_ASSETS, index=index)
    return Panel(returns, pd.Series(.03, index=index),
                 pd.Series(rng.uniform(12, 38, len(index)), index=index))


def simulate(panel: Panel, g: dict) -> dict:
    target = strategy.target_weights(panel.returns, panel.vix, g)
    result = engine.run(panel.returns, target, panel.y10, band=g["band"],
                        dd_brake=g["dd_brake"], dd_scale=g["dd_scale"])
    return {**result, "target": target}


def compare(before, after, k):
    # k is the first future row. Execution lag hides a lead at k-1 in
    # held weights, so compare decisions before limits and execution too.
    return (before["target"].iloc[:k].equals(after["target"].iloc[:k]) and
            before["returns"].iloc[:k].equals(after["returns"].iloc[:k]) and
            before["held"].iloc[:k+1].equals(after["held"].iloc[:k+1]))


def fixed_rules():
    chooser = random.Random(7)
    return [strategy.random_genome(chooser) for _ in range(5)]


def shuffle_future(panel: Panel, seed: int, k: int) -> Panel:
    """Reorder returns from row k onward, keeping rates and volatility fixed."""
    r = panel.returns.copy()
    order = np.random.default_rng(10000 + seed + k).permutation(len(r)-k)
    r.iloc[k:] = panel.returns.iloc[k + order].to_numpy()
    return Panel(r, panel.y10, panel.vix)


def audit():
    rules = fixed_rules()
    total = matched = controls = detected = 0
    for seed in range(10):
        panel = load_panel(seed)
        ref = [simulate(panel, g) for g in rules]
        for k in (120, 240, 360):
            changed = shuffle_future(panel, seed, k)
            r = changed.returns
            # Isolate a faulty decision using next month's return as its
            # target. Keep both books identical to exercise the target check.
            original = {**ref[0], "target": panel.returns[["EQ_US"]].shift(-1)}
            faulty = {**ref[0], "target": r[["EQ_US"]].shift(-1)}
            detected += int(not compare(original, faulty, k))
            controls += 1
            for g, base in zip(rules, ref, strict=True):
                matched += int(compare(base, simulate(changed, g), k))
                total += 1
    return dict(comparisons=total, unchanged=matched, controls=controls, detected=detected)


def main():
    counts = audit()
    print(json.dumps(counts, sort_keys=True))
    if counts != dict(comparisons=150, unchanged=150, controls=30, detected=30):
        raise SystemExit("Timing checks or positive controls failed")


if __name__ == "__main__":
    main()
