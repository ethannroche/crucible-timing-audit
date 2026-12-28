"""Offline audit of seasonally adjusted BLS payroll-change vintages, in thousands."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict, dataclass
import hashlib
import io
import json
from pathlib import Path

SOURCE = "https://www.bls.gov/web/empsit/cesnaicsrev.htm"
DATA = Path(__file__).with_name("resources") / "Payroll vintages.csv"
DIGEST = "97ae3ddfb96af62f94b32a8801404dff9a4ae65771082cd5e2a2d7a774e34636"
COLUMNS = ("month", "first", "second", "third", "second_minus_first",
           "third_minus_second", "third_minus_first")
MONTHS = [f"{year}-{month:02}" for year in range(1979, 2026) for month in range(1, 13)]
EXCLUSIONS = {"2003-03": "redesign", "2003-04": "redesign", "2025-10": "no first column"}
SPECIAL = {
    "2003-03": ("-108", "-124", "0", "-16", "NA***", "NA***"),
    "2003-04": ("-48", "0", "0", "NA***", "NA***", "NA***"),
    "2025-09": ("119", "-(A)", "108", "-(A)", "-(A)", "-11"),
    "2025-10": ("-(A)", "-105 (B)", "-173", "-(A)", "-68", "-(A)"),
}


@dataclass(frozen=True)
class Estimate:
    month: str
    first: int
    second: int | None
    third: int


def snapshot(path: Path = DATA) -> list[list[str]]:
    # Normalize Git working-tree line endings, never numerical values.
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Payroll snapshot differs from the published extract")
    reader = csv.reader(io.StringIO(raw.decode("utf-8")))
    if tuple(next(reader)) != COLUMNS:
        raise ValueError("Wrong columns")
    return list(reader)


def compare_table(text: str, expected: list[list[str]]) -> None:
    """Independently compare a pasted tabular copy of the BLS table to all 564 rows."""
    names = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    seen = {}
    for line in text.splitlines():
        cells = [" ".join(s.split()) for s in line.split("\t" if "\t" in line else "|")]
        if len(cells) < 2 or not cells[1].isdigit() or not 1979 <= int(cells[1]) <= 2025:
            continue
        label = cells[0].lower().rstrip(".")[:3]
        if label not in names:
            continue
        month = f"{cells[1]}-{names.index(label)+1:02}"
        if month in seen or len(cells) < 8:
            raise ValueError(f"{month}: duplicate or truncated row")
        seen[month] = cells[2:8]
    for month, *values in expected:
        if seen.get(month) != values:
            raise ValueError(f"{month}: missing or different source cells {seen.get(month)!r}")


def validate(rows: list[list[str]]) -> tuple[list[Estimate], list[dict]]:
    if [r[0] for r in rows if r] != MONTHS or len(rows) != len(MONTHS):
        raise ValueError("Need exactly one ordered row per month from January 1979 to December 2025")
    sample, warnings = [], []
    for month, *cells in rows:
        if month in SPECIAL and tuple(cells) != SPECIAL[month]:
            raise ValueError(f"{month}: source exception changed")
        if month in EXCLUSIONS:
            continue
        a, b, c, ab, bc, ac = cells
        first, third = int(a), int(c)
        if third - first != int(ac):
            raise ValueError(f"{month}: first-to-third arithmetic")
        second = None if month == "2025-09" else int(b)
        if second is not None:
            if second - first != int(ab):
                raise ValueError(f"{month}: first-to-second arithmetic")
            if third - second != int(bc):
                if (month, second, third, int(bc)) != ("2023-09", 297, 262, -34):
                    raise ValueError(f"{month}: second-to-third arithmetic")
                warnings.append(dict(month=month, field="third_minus_second",
                                     displayed=int(bc), calculated=third-second))
        sample.append(Estimate(month, first, second, third))
    return sample, warnings


def counts(sample: list[Estimate]) -> dict:
    return dict(months=len(sample),
                gain_to_loss=sum(x.first > 0 > x.third for x in sample),
                loss_to_gain=sum(x.first < 0 < x.third for x in sample),
                reversals=sum(x.first*x.third < 0 for x in sample))


def study(rows: list[list[str]]) -> dict:
    usable, warnings = validate(rows)
    changes = [x for x in usable if x.first*x.third < 0]
    matched = [x for x in usable if x.second is not None and x.first and x.second and x.third]
    first = {x.month for x in matched if x.first*x.third < 0}
    second = {x.month for x in matched if x.second*x.third < 0}
    bands = []
    for width in (0, 25, 50, 75, 100):
        kept = [x for x in usable if abs(x.first) > width]
        bands.append(dict(width=width, deferred=len(usable)-len(kept), **counts(kept)))
    return dict(source=SOURCE, units="thousands of jobs, seasonally adjusted", rows=len(rows),
                excluded=EXCLUSIONS, warnings=warnings, comparable=counts(usable),
                reversals=[asdict(x) for x in changes],
                zero_endpoints=[asdict(x) for x in usable if x.first*x.third == 0],
                positive_flag_changes=sum((x.first > 0) != (x.third > 0) for x in usable),
                periods={"1979-01 to 2003-02": counts([x for x in usable if x.month < "2003-03"]),
                         "2003-05 to 2025-12": counts([x for x in usable if x.month > "2003-04"])},
                sensitivity=bands,
                paired=dict(months=len(matched), first_opposite=len(first),
                            second_opposite=len(second), first_only=sorted(first-second),
                            second_only=sorted(second-first), both=sorted(first & second)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, help="BLS table pasted as TSV or pipe-delimited text")
    parser.add_argument("--html", type=Path, help="write a new standalone report")
    args = parser.parse_args()
    try:
        rows = snapshot()
        if args.compare:
            compare_table(args.compare.read_text(encoding="utf-8-sig"), rows)
        report = study(rows)
        if args.html:
            from .payrollreport import render
            html = render(report)
            with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(html)
        print(json.dumps(dict(sha256=DIGEST, **report), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
