import json
from io import StringIO

import pytest

from crucible.availability import audit_availability, main

HEADER = "decision_at,field,available_at\n"
T = "2025-01-31T21:00:00Z"


def test_boundary_at_same_instant_and_one_microsecond_later():
    data = (HEADER + f"{T},same,2025-01-31T16:00:00-05:00\n"
            f"{T},future,2025-01-31T21:00:00.000001Z\n"
            f"{T},unknown,\n{T},early,2025-01-31T20:00:00Z\n")
    result = audit_availability(StringIO(data))
    assert result["counts"] == {"on_time": 2, "late": 1, "unknown": 1}
    assert [(x["line"], x["status"]) for x in result["issues"]] == [(3, "late"), (4, "unknown")]
    assert result["issues"][-1]["available_at"] is None


@pytest.mark.parametrize("bad", [
    "", HEADER, HEADER + f"{T},,",
    HEADER + f"{T},rate,2025-01-31T21:00:00",
    HEADER + f"{T},rate,2025-01-31T21:00:00-00:00",
    HEADER + f"{T},rate,2025-01-31T21:00:00+01:60",
    HEADER + f"{T},rate,2025-01-31T21:00:00.0000001Z",
    HEADER + f"{T},rate,{T}\n2025-01-31T16:00:00-05:00,rate,",
    HEADER + f"{T},rate,{T},extra",
    HEADER + f"2025-02-29T21:00:00Z,rate,{T}",
])
def test_incomplete_ambiguous_and_duplicate_observations(bad):
    with pytest.raises(ValueError):
        audit_availability(StringIO(bad))


def test_cli_exit_codes(tmp_path, capsys):
    path = tmp_path / "ledger.csv"
    path.write_text(HEADER + f"{T},rate,{T}\n")
    main([str(path)])
    assert not json.loads(capsys.readouterr().out)["issues"]
    for data, code in [(f"{T},rate,", 1), (f"{T},rate,2025-02-01T00:00:00Z", 1),
                       ("broken", 2)]:
        path.write_text(HEADER + data + "\n")
        with pytest.raises(SystemExit) as ex:
            main([str(path)])
        assert ex.value.code == code
        out = capsys.readouterr().out
        if code == 1:
            assert len(json.loads(out)["issues"]) == 1
        else:
            assert out == ""
