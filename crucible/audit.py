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
    return engine.run(panel.returns, target, panel.y10, band=g["band"],
                      dd_brake=g["dd_brake"], dd_scale=g["dd_scale"])


def compare(before, after, k):
    # k is the first future row. Check net returns and the next held weights.
    return (before["returns"].iloc[:k].equals(after["returns"].iloc[:k]) and
            before["held"].iloc[:k+1].equals(after["held"].iloc[:k+1]))


def audit():
    chooser = random.Random(7)
    rules = [strategy.random_genome(chooser) for _ in range(5)]
    total = matched = controls = detected = 0
    for seed in range(10):
        panel = load_panel(seed)
        ref = [simulate(panel, g) for g in rules]
        for k in (120, 240, 360):
            r = panel.returns.copy()
            order = np.random.default_rng(10000 + seed + k).permutation(len(r)-k)
            r.iloc[k:] = panel.returns.iloc[k + order].to_numpy()
            # Positive control intentionally credits next month's return at t.
            original = panel.returns["EQ_US"].shift(-1)
            faulty = r["EQ_US"].shift(-1)
            detected += int(original.iloc[k-1] != faulty.iloc[k-1])
            controls += 1
            changed = Panel(r, panel.y10, panel.vix)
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
