from crucible import controls


def test_controls_separate_shuffling_from_truncation():
    rows = list(controls.check_seed(0))
    assert len(rows) == 18
    result = controls.summarize(rows)
    assert result["unexpected"] == []
    patterns = {
        "trailing_max": (0, 0), "next_return": (3, 3),
        "full_sample_max": (0, 3), "next_volatility": (0, 3),
        "next_rate": (0, 3), "misdated_input": (0, 0),
    }
    assert {key: (t["shuffle"], t["prefix"]) for key, t in result["cases"].items()} == patterns
    for row in rows:
        diff = row["first_prefix_change"]
        if row["prefix_changed"]:
            assert diff["asset"] == "EQ_US"
            assert diff["field"] == "target"
            if row["case"] == "full_sample_max":
                assert diff["date"] == "1980-01-31"
            else:
                assert diff["date"] == row["through"]
        else:
            assert diff is None


def test_shifted_input_really_contains_future_information():
    panel = controls._fixture(1)
    assert (panel.returns["misdated"].iloc[:-1].to_numpy()
            == panel.returns["EQ_US"].iloc[1:].to_numpy()).all()


def test_an_unexpected_detection_or_missed_control_is_visible():
    rows = list(controls.check_seed(3))
    rows[0]["shuffle_changed"] = True
    rows[3]["prefix_changed"] = False
    assert controls.summarize(rows)["unexpected"] == [rows[0], rows[3]]
