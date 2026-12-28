from pathlib import Path

import pytest

from crucible import controls


@pytest.fixture(scope="module")
def runs():
    return {seed: list(controls.check_seed(seed)) for seed in range(10)}


def test_report_reproduces_each_panel_and_cutoff(tmp_path, monkeypatch, runs):
    monkeypatch.setattr(controls, "check_seed", runs.__getitem__)
    output = tmp_path / "timing.html"
    controls.main(["--html", str(output)])
    html = output.read_text(encoding="utf-8")
    assert html.count("<details>") == 6
    assert html.count("<tr><td>") == 180
    assert "0.440%" in html and "4.562%" in html
    assert "<script" not in html and "https://" not in html
    assert html == (Path(__file__).resolve().parents[1] / "examples/Timing report.html").read_text(encoding="utf-8")


def test_report_cannot_replace_a_file(tmp_path, monkeypatch, runs):
    monkeypatch.setattr(controls, "check_seed", runs.__getitem__)
    output = tmp_path / "timing.html"
    output.write_text("original")
    with pytest.raises(SystemExit) as error:
        controls.main(["--html", str(output)])
    assert error.value.code == 2
    assert output.read_text() == "original"


@pytest.mark.parametrize("fault", ["duplicate", "unexpected", "omitted"])
def test_report_rejects_incomplete_or_wrong_controls(tmp_path, monkeypatch, runs, fault):
    def broken(seed):
        batch = list(runs[seed])
        if seed == 1:
            if fault == "duplicate":
                batch[0] = batch[1]
            elif fault == "unexpected":
                batch[0] = {**batch[0], "prefix_changed": True}
            else:
                batch.pop()
        return batch

    monkeypatch.setattr(controls, "check_seed", broken)
    output = tmp_path / "timing.html"
    with pytest.raises(SystemExit, match="Unexpected control"):
        controls.main(["--html", str(output)])
    assert not output.exists()
