from pathlib import Path
import json
import numpy as np
import pandas as pd
import pytest

from crucible.attribution import matched, explain


def example():
    idx = pd.date_range("2011-01-31", periods=24, freq="ME")
    tiles = [[.4,.3,.2,.1],[.3,.3,.1,.1],[0,0,0,0]]
    return pd.DataFrame(tiles*8,index=idx)


def test_exposure_including_cash_and_future_immunity():
    book = example()
    out = matched(book)
    np.testing.assert_allclose(out.sum(axis=1),book.sum(axis=1))
    assert out.iloc[1].tolist()==pytest.approx([.2]*4)
    assert out.iloc[2].sum()==0
    pd.testing.assert_frame_equal(matched(book.iloc[:12]),out.iloc[:12])


@pytest.mark.parametrize("bad",[-.1,.7,np.nan,np.inf])
def test_invalid_book(bad):
    book=example()
    book.iloc[0,0]=bad
    with pytest.raises(ValueError):
        matched(book)


def test_no_choice_means_no_sector_contribution():
    weights=matched(example())
    r=example()/10
    row=explain(r,r[0]*0,weights,20)
    assert row["net_choice_pp"]==row["gross_choice_pp"]==0
    assert row["choice_block_95_pp"]==[0,0]


def test_all_equal_returns_cancel_sector_before_fees():
    book=example()
    # Rotate into the lighter names even as total exposure falls.
    book.iloc[1::3] = [.1,.1,.3,.3]
    r=book*0+.01
    row=explain(r, r[0]*0, book, 20)
    assert row["gross_choice_pp"]==0
    assert row["gross_exposure_pp"]<0
    assert row["net_choice_pp"]<0


def test_saved_comparison_reconciles_to_original_protocol():
    root=Path(__file__).resolve().parents[1]/'examples'
    main=json.loads((root/'Rotation.json').read_text())
    diag=json.loads((root/'Attribution.json').read_text())
    assert main["panel_sha256"]==diag["panel_sha256"]
    for period, scenarios in diag["periods"].items():
        for cost,row in scenarios.items():
            calc=sum(row[k] for k in ["gross_choice_pp","gross_exposure_pp","relative_cost_pp"])
            assert abs(calc-row["net_vs_equal_pp"])<.000003
            if cost in main["periods"][period]:
                for k in ["core","equal"]:
                    assert row["net_cagr_pct"][k]==main["periods"][period][cost][k]["cagr_pct"]
