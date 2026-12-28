"""Reproduce a 2016–2025 coverage comparison from two exact public files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from .payroll import MONTHS, snapshot, validate

FED = "142bdb8cbf06a40415dfd424d7f139b663b11491732403dc30cc89ca175a150e"
VERTEX = "d324eb177507d9e6c0f6f29d95240733ac3841b36904017568a97f4dbea2befb"
WINDOW = MONTHS[-120:]


def pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{path.name} changed. Check the source edition before comparing.")
    return data


def number(value: str) -> int | None:
    if value in ("", "#N/A"):
        return None
    n = Decimal(value)
    if not n.is_finite() or int(n) != n:
        raise ValueError(f"Expected a whole number of thousands, got {value!r}")
    return int(n)


def fed_table(raw: bytes) -> dict:
    # This is a reader for the pinned EMPLOY workbook only. Column E is a later vintage.
    result = {}
    with ZipFile(io.BytesIO(raw)) as z:
        strings = ["".join(s.itertext()) for s in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(z.read("xl/worksheets/sheet2.xml"))
        for row in sheet.findall(".//{*}row"):
            cells = {}
            for cell in row.findall("{*}c"):
                value = cell.findtext("{*}v")
                if value:
                    cells[cell.get("r")[0]] = strings[int(value)] if cell.get("t") == "s" else value
            month = cells.get("A", "").replace(":", "-")
            if month in WINDOW:
                if month in result:
                    raise ValueError(f"Duplicate Fed observation {month}")
                result[month] = tuple(number(cells[c]) for c in "BCD")
    return result


def vertex_table(raw: bytes) -> dict:
    result = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if row["series"] == "payrolls" and row["month"] in WINDOW:
            month = row["month"]
            if month in result or row["unit"] != "thousand_jobs_change":
                raise ValueError(f"Invalid payroll row {month}")
            result[month] = tuple(number(row[k]) for k in ("first", "second", "third"))
    return result


def reconcile(fed: dict, vertex: dict) -> dict:
    for name, source in (("Fed", fed), ("Vertex", vertex)):
        if sorted(source) != WINDOW:
            raise ValueError(f"{name} must contain all 120 reference months, including missing values")
    if fed != vertex:
        raise ValueError("The three release columns do not match across the two external tables")
    sample, _ = validate(snapshot())
    bls = {x.month: (x.first, x.second, x.third) for x in sample if x.month in WINDOW}

    def eligible(table):
        return {m for m, (a, _, c) in table.items() if a is not None and c is not None}

    def flips(table, dates):
        return {m for m in dates if table[m][0]*table[m][2] < 0}

    left, right = eligible(bls), eligible(fed)
    both = left & right
    return dict(window=[WINDOW[0], WINDOW[-1]], fed_vertex_cells_compared=3*len(WINDOW),
                bls_pairs=len(left), archive_pairs=len(right), shared_pairs=len(both),
                shared_reversal_disagreements=sorted(flips(bls, both) ^ flips(fed, both)),
                no_pair_either=sorted(set(WINDOW) - left - right),
                bls_only=sorted(left-right), archive_only=sorted(right-left),
                bls_reversals=sorted(flips(bls, left)), archive_reversals=sorted(flips(fed, right)),
                common_value_differences=[
                    dict(month=m, column=k, bls=x, archive=y)
                    for m in sorted(both)
                    for k, x, y in zip(("first", "second", "third"), bls[m], fed[m])
                    if x is not None and y is not None and x != y
                ])


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workbook", type=Path)
    cli.add_argument("monthly", type=Path)
    args = cli.parse_args()
    try:
        totals = reconcile(fed_table(pinned(args.workbook, FED)), vertex_table(pinned(args.monthly, VERTEX)))
        print(json.dumps(totals, indent=2))
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
