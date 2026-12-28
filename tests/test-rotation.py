"""Checks for the public industry replay. No data download or account needed."""
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd
import pytest

from crucible import rotation as rot
from crucible.rotationreport import render


def sample(n=30):
    idx = rot.DATES[:n]
    return pd.DataFrame(.01, index=idx, columns=list('FEDCBA')), pd.Series(0., index=idx)


def test_buffer_holds_fifth_exits_sixth_respects_cash_hurdle():
    scores = pd.DataFrame([[6, 5, 4, 3, 2, 1], [6, 5, 2, 4, 3, 1],
                           [6, 5, 1, 4, 3, 2], [6, 5, 1, 4, 3, 2]], columns=list('ABCDEF'))
    weights = rot.incumbents(scores, pd.Series([0., 0., 0., 5.]))
    assert [''.join(row[row > 0].index) for _, row in weights.iterrows()] == ['ABC', 'ABC', 'ABD', 'A']
    assert weights.sum(axis=1).values == pytest.approx([1., 1., 1., 1/3])


def test_ties_and_delay_are_stable_even_when_future_changes():
    r, cash = sample()
    a = rot.execution_targets(r, cash)
    assert rot.DELAY == 2
    for key in ('reference', 'buffer'):
        assert a[key].iloc[:13].sum().sum() == 0
        assert a[key].iloc[13].loc[list('ABC')].sum() == pytest.approx(1.)
    r.iloc[15:, :] = -.3
    b = rot.execution_targets(r, cash)
    for key in a:
        pd.testing.assert_frame_equal(a[key].iloc[:17], b[key].iloc[:17])
        assert b[key].min().min() >= 0 and b[key].sum(axis=1).max() <= 1 + 1e-12
    assert b['buffer'].iloc[17].sum() == 0
    assert b['core'].iloc[17].sum() == pytest.approx(.6)


def test_all_cash_earns_bills_without_industry_charges():
    r, cash = sample()
    cash[:] = .001
    book = rot.funded_path(r, cash, r*0, 50)
    np.testing.assert_allclose(book.net, cash)
    assert book.traded.sum() == book.costs.sum() == 0


def test_entry_and_liquidation_both_funded():
    r, bills = sample(1)
    w = r*0
    w.iloc[0, 0] = .5
    book = rot.funded_path(r*0, bills, w, 20, 0)
    expected = .002/(1+.5*.002)
    assert book.net.iloc[0] == pytest.approx(-expected)
    assert book.costs[0] == pytest.approx(expected)


def test_drift_charged_on_unchanged_targets():
    r, bills = sample(2)
    r[:] = 0.
    r.iloc[0, 0] = 1.
    w = r*0
    w.iloc[:, :2] = .5
    book = rot.funded_path(r, bills, w, 0, 0)
    assert book.traded == pytest.approx([1., 1 + 1/3])
    assert book.net.to_list() == pytest.approx([.5, 0.])


@pytest.mark.parametrize("weight", [-.1, .5001, np.nan, .2])
def test_rejects_short_concentrated_missing_and_overfunded_books(weight):
    r, bills = sample()
    with pytest.raises(ValueError):
        rot.funded_path(r, bills, r*0 + weight, 20)


def test_blocks_are_paired_and_aligned():
    _, x = sample(24)
    x.iloc[:12] = -.02
    assert rot.paired(x, x) == [0., 0.]
    with pytest.raises(ValueError):
        rot.paired(x, x[::-1])


def test_pin_trim_missing_reordered_and_revised_rows(tmp_path):
    fn = tmp_path / 'panel.zip'
    rows = [d.strftime('%Y%m')+',1.20\n' for d in rot.DATES]
    digest = hashlib.sha256(''.join(rows).encode()).hexdigest()
    def parse(data):
        with zipfile.ZipFile(fn, 'w') as archive:
            archive.writestr('series.csv', ',A\n195912,0\n'+''.join(data)+'202601,5\n')
        return rot.panel(fn, ('A',), digest)
    assert len(parse(rows)) == 792 and parse(rows).iloc[-1, 0] == pytest.approx(.012)
    for bad in (rows[1:], rows[::-1], rows[:-1]+['202512,3.00\n']):
        with pytest.raises(ValueError):
            parse(bad)


def test_saved_report_fails_the_frozen_rule():
    source = Path(__file__).resolve().parents[1] / 'examples'
    result = json.loads((source/'Rotation.json').read_text())
    assert result['qualifies'] is False and result['panel_sha256'] == rot.PINS
    assert not result['criteria']['20']['market'] and not result['criteria']['50']['equal']
    assert render(result) == (source/'Rotation.html').read_text()
