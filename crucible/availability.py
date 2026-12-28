"""Check a supplied record of when each input became available for a decision."""

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re

COLUMNS = ("decision_at", "field", "available_at")
STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _utc(value):
    if not STAMP.fullmatch(value) or value.endswith("-00:00"):
        raise ValueError("supply an ISO timestamp with seconds and a known UTC offset")
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def audit_availability(lines):
    """Evaluate only declared observations. Equality is allowed at decision time."""
    source = csv.reader(lines, strict=True)
    if tuple(next(source, [])) != COLUMNS:
        raise ValueError("expected header " + ",".join(COLUMNS))
    counts = {"on_time": 0, "late": 0, "unknown": 0}
    seen, issues = set(), []
    for row in source:
        line = source.line_num
        if len(row) != len(COLUMNS):
            raise ValueError(f"expected three values at line {line}")
        decision, field, release = (s.strip() for s in row)
        if not field or not field.isprintable():
            raise ValueError(f"provide a field name at line {line}")
        try:
            at = _utc(decision)
            known = _utc(release) if release else None
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"invalid timestamp at line {line}: {exc}") from exc
        key = (at, field)
        if key in seen:
            raise ValueError(f"repeated decision and field at line {line}")
        seen.add(key)
        status = "unknown" if known is None else "late" if known > at else "on_time"
        counts[status] += 1
        if status != "on_time":
            issues.append(dict(line=line, decision_at=decision, field=field,
                               available_at=release or None, status=status))
    if not seen:
        raise ValueError("provide at least one observation")
    return dict(observations=len(seen), counts=counts, issues=issues)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="local CSV of decision and release times")
    args = parser.parse_args(argv)
    try:
        with args.csv.open(encoding="utf-8-sig", newline="") as f:
            report = audit_availability(f)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(report, sort_keys=True, indent=2))
    if report["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
