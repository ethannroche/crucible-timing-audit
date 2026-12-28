"""Post-study diagnostic. Match monthly risky exposure while removing sector choices."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from . import rotation


def matched(weights):
    """Use only the already executable weights, with no further shift or forecast."""
    if (weights.empty or not weights.columns.is_unique or not weights.index.is_unique
            or not np.isfinite(weights).all().all() or weights.min().min() < 0
            or weights.sum(axis=1).max() > 1+1e-12):
        raise ValueError("Expected a complete long-only funded book")
    n = weights.shape[1]
    equal = weights.sum(axis=1).to_numpy()[:,None]/n
    return pd.DataFrame(np.repeat(equal,n,axis=1),index=weights.index,columns=weights.columns)


def growth(net):
    return float(np.expm1(np.log1p(net).mean()*12)*100)


def explain(r, bills, active, bps):
    flat = pd.DataFrame(1/r.shape[1],index=r.index,columns=r.columns)
    books = {"core": active, "matched": matched(active), "equal": flat}
    paths = {k:rotation.funded_path(r, bills, w, bps) for k,w in books.items()}
    rate = {k:growth(v.net) for k,v in paths.items()}
    frictionless = {k:growth(rotation.funded_path(r,bills,w,0,0).net) for k,w in books.items()}
    sector = frictionless["core"]-frictionless["matched"]
    timing = frictionless["matched"]-frictionless["equal"]
    total = rate["core"]-rate["equal"]
    bounds = rotation.paired(paths["core"].net, paths["matched"].net)
    return {"months":len(r), "net_cagr_pct":{k:round(v,6) for k,v in rate.items()},
            "net_choice_pp":round(rate["core"]-rate["matched"],6),
            "choice_block_95_pp":bounds,
            "gross_choice_pp":round(sector,6), "gross_exposure_pp":round(timing,6),
            "relative_cost_pp":round(total-sector-timing,6),"net_vs_equal_pp":round(total,6)}


def analyze(directory):
    r,bills,_ = rotation.read_inputs(directory)
    book = rotation.execution_targets(r,bills)["core"]
    out = {}
    for lo,hi in ((1962,1999),(2000,2010),(2011,2025),(2011,2015),(2016,2020),(2021,2025)):
        sample = r.loc[str(lo):str(hi)]
        out[f"{lo}-{hi}"] = {
            str(cost):explain(sample,bills.loc[sample.index],book.loc[sample.index],cost)
            for cost in (20,50)}
    return {"panel_sha256":rotation.PINS, "diagnostic_only":True,"periods":out}


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory",type=Path)
    print(json.dumps(analyze(cli.parse_args().directory),indent=2,allow_nan=False))
