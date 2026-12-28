"""Independent checks of the direction, denominators, missingness and offline assets."""
from calendar import month_abbr
from pathlib import Path
import json
import subprocess
import sys

import pytest

from crucible import archives, payroll
from crucible.payrollreport import render

ROOT = Path(__file__).resolve().parents[1]


def test_direction_and_zero_are_different_events():
    s = payroll.study(payroll.snapshot())
    assert s["comparable"] == dict(months=561, gain_to_loss=9, loss_to_gain=22, reversals=31)
    assert s["zero_endpoints"] == [dict(month="2011-08", first=0, second=57, third=104)]
    assert s["positive_flag_changes"] == 32
    assert [x["month"] for x in s["reversals"] if x["first"] > 0] == [
        "1979-04", "1990-04", "1994-01", "2002-02", "2002-03", "2002-04",
        "2025-06", "2025-08", "2025-12"]


def test_shutdown_and_redesign_exceptions():
    ids = {x.month: x for x in payroll.validate(payroll.snapshot())[0]}
    assert sorted(set(payroll.MONTHS)-ids.keys()) == ["2003-03", "2003-04", "2025-10"]
    assert ids["2025-09"] == payroll.Estimate("2025-09", 119, None, 108)
    assert ids["2025-08"] == payroll.Estimate("2025-08", 22, -4, -26)
    assert ids["2025-06"] == payroll.Estimate("2025-06", 147, 14, -13)


def test_malformed_snapshot_fails(tmp_path):
    copy = tmp_path / "Edited.csv"
    copy.write_bytes(payroll.DATA.read_bytes().replace(b"2025-08,22,", b"2025-08,21,"))
    with pytest.raises(ValueError, match="differs"):
        payroll.snapshot(copy)


@pytest.mark.parametrize("month,field", [("2003-03", 6), ("2025-10", 1), ("2007-04", 4),
                                         ("2025-09", 2), ("2011-01", 5), ("2025-08", 6)])
def test_editing_markers_or_revision_cells_raises(month, field):
    rows = payroll.snapshot()
    rows[payroll.MONTHS.index(month)][field] = "999"
    with pytest.raises(ValueError):
        payroll.validate(rows)


def test_no_duplicate_months_or_gaps():
    rows = payroll.snapshot()
    with pytest.raises(ValueError):
        payroll.validate(rows[:-1])
    with pytest.raises(ValueError):
        payroll.validate([rows[0]]+rows[:-1])


def test_source_discrepancy_is_visible():
    s = payroll.study(payroll.snapshot())
    assert s["warnings"] == [dict(month="2023-09", field="third_minus_second",
                                   displayed=-34, calculated=-35)]


def test_paired_denominators_and_reversals():
    p = payroll.study(payroll.snapshot())["paired"]
    assert p["months"] == 559
    assert len(p["first_only"]) == 17 and len(p["both"]) == 14
    assert p["second_only"] == ["1999-05"]
    assert p["first_opposite"] == 31 and p["second_opposite"] == 15


def test_abstention_does_not_reclassify_a_small_change():
    s = payroll.study(payroll.snapshot())
    assert [(r["months"], r["reversals"]) for r in s["sensitivity"]] == [
        (560, 31), (528, 18), (496, 11), (463, 4), (436, 2)]
    assert [(r["months"], r["reversals"]) for r in s["periods"].values()] == [(290, 21), (271, 10)]


def test_pasted_rows_require_exact_source_values():
    rows = payroll.snapshot()
    lines = ["\t".join([month_abbr[int(d[-2:])]+".", d[:4], *values, "other"])
             for d, *values in reversed(rows)]
    raw = "\n".join(lines)
    payroll.compare_table(raw, rows)
    with pytest.raises(ValueError, match="2025-12"):
        payroll.compare_table(raw+"\n"+lines[0], rows)
    with pytest.raises(ValueError, match="2025-12"):
        payroll.compare_table(raw.replace("50\t48\t-17", "50\t48\t17"), rows)


def test_render_is_reproducible_and_write_is_exclusive(tmp_path):
    html = render(payroll.study(payroll.snapshot()))
    assert html == (ROOT/"examples/Payroll report.html").read_text(encoding="utf-8")
    path = tmp_path/"Keep.html"
    path.write_text("existing")
    result = subprocess.run([sys.executable, "-B", "-S", "-m", "crucible.payroll", "--html", str(path)],
                            cwd=ROOT, capture_output=True)
    assert result.returncode == 2 and path.read_text() == "existing"


def test_archive_comparison_replays_with_documented_differences():
    # Construct a fixture from the documented exceptions. Real files are independently optional.
    sample, _ = payroll.validate(payroll.snapshot())
    common = {x.month: (x.first, x.second, x.third) for x in sample if x.month in archives.WINDOW}
    common.update({"2020-02": (273, 275, 230), "2020-03": (-701, -870, -1373),
                   "2020-04": (-20500, -20687, -20787), "2025-07": (73, 79, None),
                   "2025-08": (22, None, None), "2025-09": (None,)*3, "2025-10": (None,)*3})
    got = archives.reconcile(common, common.copy())
    assert got == json.loads((ROOT/"examples/Archive comparison.json").read_text())
    assert (got["archive_pairs"], got["bls_pairs"]) == (116, 119)
    assert set(got["bls_reversals"]) - set(got["archive_reversals"]) == {"2025-08"}
    with pytest.raises(ValueError, match="do not match"):
        archives.reconcile(common, {**common, "2025-07": (73, 79, 72)})
    with pytest.raises(ValueError, match="120"):
        archives.reconcile(common, {})


def test_external_inputs_require_whole_units_and_pinned_files(tmp_path):
    assert archives.number("0.0000") == 0
    assert archives.number("#N/A") is None
    with pytest.raises(ValueError):
        archives.number("3.5")
    with pytest.raises(ValueError, match="edition"):
        archives.pinned(payroll.DATA, archives.FED)
