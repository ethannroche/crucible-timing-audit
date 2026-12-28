"""Measure which deliberately bad inputs and decisions each timing check catches."""
import argparse
import json
from pathlib import Path

from . import engine
from .audit import Panel, compare, load_panel, shuffle_future
from .prefix import replay_prefixes

# Expected changes under (returns-only shuffle, prefix replay) for these fixtures.
EXPECTED = {
    "trailing_max": (False, False),
    "next_return": (True, True),
    "full_sample_max": (False, True),
    "next_volatility": (False, True),
    "next_rate": (False, True),
    "misdated_input": (False, False),
}
CUTS = (120, 240, 360)


def _fixture(seed):
    p = load_panel(seed)
    r = p.returns.copy()
    # Plant a unique extreme after every cutoff, independent of random sampling.
    r.iloc[-1, r.columns.get_loc("EQ_US")] = 1.0
    # The regular audit uses a constant rate. A varying path is essential here.
    rate = p.y10 + 0.00001 * p.y10.index.to_series().rank()
    # An upstream error: a value already labeled with the wrong month before
    # either replay starts. Neither perturbation can recover its original date.
    r["misdated"] = r["EQ_US"].shift(-1, fill_value=0.0)
    return Panel(r, rate, p.vix)


def _run(panel, rule):
    r = panel.returns["EQ_US"]
    case = rule["case"]
    if case == "trailing_max":
        decision = r / r.abs().cummax().clip(lower=1e-12)
    elif case == "next_return":
        decision = r.shift(-1, fill_value=0.0)
    elif case == "full_sample_max":
        decision = r / r.abs().max()
    elif case == "next_volatility":
        decision = panel.vix.shift(-1, fill_value=0.0) / 100
    elif case == "next_rate":
        decision = panel.y10.shift(-1, fill_value=0.0)
    elif case == "misdated_input":
        decision = panel.returns["misdated"]
    else:
        raise ValueError("unknown control")
    target = decision.to_frame("EQ_US")
    return dict(engine.run(r.to_frame(), target, panel.y10), target=target)


def check_seed(seed):
    """Run the same panel through both audits. No market or user data required."""
    panel = _fixture(seed)
    shuffled = [shuffle_future(panel, seed, k) for k in CUTS]
    for case in EXPECTED:
        rule = {"case": case}
        baseline = _run(panel, rule)
        replays = replay_prefixes(panel, rule, CUTS, runner=_run)
        for k, alternative, check in zip(CUTS, shuffled, replays, strict=True):
            yield {
                "case": case, "seed": seed, "cutoff": k, "through": check["through"],
                "shuffle_changed": not compare(baseline, _run(alternative, rule), k),
                "prefix_changed": check["first_change"] is not None,
                "first_prefix_change": check["first_change"],
            }


def summarize(rows):
    counts = {case: {"comparisons": 0, "shuffle": 0, "prefix": 0} for case in EXPECTED}
    unexpected = []
    for row in rows:
        case = row["case"]
        tally = counts[case]
        changes = row["shuffle_changed"], row["prefix_changed"]
        tally["comparisons"] += 1
        tally["shuffle"] += int(changes[0])
        tally["prefix"] += int(changes[1])
        if changes != EXPECTED[case]:
            unexpected.append(row)
    return {"cases": counts, "unexpected": unexpected}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--html", type=Path, help="write an offline report at a new path")
    output.add_argument("--json", action="store_true", help="include each cutoff and mismatch")
    args = parser.parse_args(argv)
    rows = [row for seed in range(10) for row in check_seed(seed)]
    report = summarize(rows)
    keys = {(row["case"], row["seed"], row["cutoff"]) for row in rows}
    expected = {(case, seed, k) for case in EXPECTED for seed in range(10) for k in CUTS}
    invalid = report["unexpected"] or keys != expected or len(rows) != len(expected)
    if args.html:
        if not invalid:
            from .report import render_controls
            page = render_controls(report, rows)
            try:
                with args.html.open("x", encoding="utf-8", newline="\n") as file:
                    file.write(page)
            except OSError as error:
                parser.error(str(error))
            print(args.html)
    elif args.json:
        print(json.dumps({**report, "rows": rows}, allow_nan=False, sort_keys=True))
    else:
        print(f"{'Synthetic control':<21} {'Shuffle':>9} {'Prefix':>9}")
        for case, tally in report["cases"].items():
            n = tally["comparisons"]
            print(f"{case:<21} {tally['shuffle']:>6}/{n} {tally['prefix']:>6}/{n}")
        print("Counts show changed comparisons. A misdated input evades both checks.")
    if invalid:
        raise SystemExit("Unexpected control result. Inspect the rows with --json.")


if __name__ == "__main__":
    main()
