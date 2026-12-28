"""Standalone report for the fixed French industry research protocol."""
from __future__ import annotations

NAMES = {"reference":"Original signal", "buffer":"Buffer only", "core":"60% core",
         "equal":"Equal industries","market":"Broad market","bills":"Bills"}


def render(results):
    periods = results["periods"]
    focus = periods["2011-2025"]
    main = focus["20"]
    core = main["core"]
    old = main["reference"]
    market = main["market"]
    costs = main["equal"]
    status = "Eligible for a separate forward test" if results["qualifies"] else "No demonstrated edge"
    cheaper = 100*(1-core["traded_per_year"]/old["traded_per_year"])
    score = "".join(f"""<tr><th scope="row">{name}</th>
<td>{main[k]['cagr_pct']:.2f}%</td><td>{main[k]['drawdown_pct']:.2f}%</td>
<td>{main[k]['excess_sharpe']:.2f}</td><td>{main[k]['traded_per_year']:.2f}×</td></tr>"""
                    for k, name in NAMES.items())
    intervals = "".join(f'<tr><th scope="row">{NAMES[k]}</th>'
                        f'<td>{core["cagr_pct"]-main[k]["cagr_pct"]:+.2f}</td>'
                        f'<td>{lo:+.2f} to {hi:+.2f}</td></tr>'
                        for k, (lo, hi) in results["difference_bounds_pp"].items())
    fees = "".join(f'<tr><th scope="row">{NAMES[key]}</th>'+
                   "".join(f'<td>{focus[v][key]["cagr_pct"]:.2f}%</td>' for v in ("5","20","50"))+'</tr>'
                   for key in ("reference","buffer","core","equal"))
    history = "".join(f'<tr><th scope="row">{dates}</th>'+
                      "".join(f'<td>{data["20"][k]["cagr_pct"]:.2f}%</td>' for k in ("core","reference","equal","market"))+
                      '</tr>' for dates, data in periods.items())
    annual = "".join(f'<tr><th scope="row">{year}</th>'+
                     "".join(f'<td>{main[k]["years"][year]:+.2f}%</td>' for k in ("core","reference","equal","market"))+
                     '</tr>' for year in core["years"])
    overview = "".join(f"""<div class="bar"><span>{label}</span><div><i style="width:{100*main[k]['cagr_pct']/16:.4f}%"></i></div>
<b>{main[k]['cagr_pct']:.2f}%</b></div>""" for k, label in (("market","Broad market"),("core","60% core"),("reference","Original signal"),("equal","Equal industries")))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>Crucible | The cost of changing positions</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f8f6ef;color:#142f36;font:17px/1.55 system-ui,sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:835px;margin:auto;padding:26px clamp(13px,4vw,55px) 58px}}
header,section,footer{{border-top:1px solid #97aba5;padding:22px 0}}header{{border-top:5px solid}}small{{font:600 .78rem/1.6 ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase}}
h1,h2{{font-family:Georgia,serif;font-weight:400;letter-spacing:-.04em;line-height:1.08;margin:.45em 0}}
h1{{font-size:clamp(2.55rem,7vw,4.45rem)}}h2{{font-size:clamp(1.6rem,4vw,2.35rem)}}
p{{margin:.72em 0}}strong,small{{color:#8e4017}}a{{color:#00635e;text-underline-offset:3px}}
figure{{margin:20px 0}}.bar{{display:grid;grid-template-columns:29fr 54fr 17fr;gap:8px;align-items:center;margin:.55em 0;font-size:clamp(.7rem,2.55vw,.97rem)}}
.bar>div{{background:#e2e4db}}.bar i{{display:block;height:15px;background:#235b5a}}.bar:nth-child(2) i{{background:#aa5427}}.bar b{{text-align:right}}
footer,figcaption,caption{{font-size:.88rem}}table{{border-collapse:collapse;width:100%;font-size:clamp(.65rem,2.8vw,.975rem)}}
th,td{{padding:9px 2px;text-align:right;border-bottom:1px solid #cad3cc}}th:first-child,caption{{text-align:left}}
caption{{margin:.8rem 0}}summary{{cursor:pointer;font-weight:700;padding:14px 0}}tr{{break-inside:avoid}}
@media print{{body{{font-size:13px}}h1{{font-size:36px}}section{{break-inside:avoid}}}}
</style></head><body><main>
<header><small>Crucible &nbsp; / &nbsp; Research only &nbsp; / &nbsp; 2011–2025</small>
<h1>Trading less cut costs.<br>The market still led.</h1>
<p><strong>{status}.</strong> The diversified rule earned a hypothetical {core['cagr_pct']:.2f}% per year after modeled costs. The uncosted U.S. market returned {market['cagr_pct']:.2f}%. The rule had {core['losing_months']} losing months in 180 and a {abs(core['drawdown_pct']):.2f}% decline from peak to trough at monthly closes.</p>
<figure>{overview}<figcaption>Compound annual growth. All bars start at zero and end at 16% on the same scale.</figcaption></figure></header>
<section><h2>What changed in the portfolio?</h2>
<p>The reference invests one third per qualifying leader. A buffer keeps an incumbent through fifth place while its momentum beats bills. The primary rule puts 60% in equally weighted industries and the remaining 40% in the buffered strategy. Empty slots earn the bill rate.</p>
<p>Annual traded notional fell {cheaper:.1f}%. Estimated annual charges fell from {old['annual_mean_charges_pct']:.2f}% to {core['annual_mean_charges_pct']:.2f}% of capital. The buffered rule alone is shown because it changes the ranking.</p>
<table><caption>At 20 basis points per dollar traded. Drawdown uses month ends. Sharpe uses monthly excess returns.</caption>
<thead><tr><th>Rule</th><th>Growth</th><th>Drawdown</th><th>Sharpe</th><th>Traded / yr</th></tr></thead>
<tbody>{score}</tbody></table>
<p>Bills are the risk-free comparison, so their excess Sharpe is zero by convention. Benchmark trading costs and turnover are set to zero. The market includes dividends. All results are before taxes.</p></section>
<section><h2>Would higher costs erase the advantage?</h2>
<table><caption>Growth at three assumed one-way trading costs</caption>
<thead><tr><th>Rule</th><th>5 bp</th><th>20 bp</th><th>50 bp</th></tr></thead><tbody>{fees}</tbody></table>
<p>At the middle cost, the primary rule led equal industries by {core['cagr_pct']-costs['cagr_pct']:.2f} percentage points a year. That small advantage disappeared at the highest cost.</p>
<table><caption>Primary rule minus comparator, in percentage points per year</caption>
<thead><tr><th>Comparator</th><th>Difference</th><th>95% block range</th></tr></thead><tbody>{intervals}</tbody></table>
<p>Five thousand resamples paired the same twelve-month blocks for both portfolios. Each range includes zero. These are sensitivity checks on one history.</p></section>
<section><h2>Did the result hold across periods?</h2>
<table><caption>Growth after modeled costs. Each window starts in cash and liquidates at its end.</caption>
<thead><tr><th>Period</th><th>Core</th><th>Original</th><th>Equal</th><th>Market</th></tr></thead><tbody>{history}</tbody></table>
<details><summary>View all 15 calendar years</summary><table>
<caption>Within the continuous 2011–2025 simulation</caption><thead><tr><th>Year</th><th>Core</th><th>Original</th><th>Equal</th><th>Market</th></tr></thead>
<tbody>{annual}</tbody></table></details></section>
<footer><strong>Limits.</strong> Revised academic industry portfolios are proxies. There is no live trading record. A target calculated in January first earns returns in March. The simulation charges for drift, purchases, sales and liquidation, plus a modeled annual 10 bp on risky capital. It cannot establish executable fills, product tracking error or future returns.
<p><a href="Strategy%20protocol.md">Protocol</a> · <a href="Rotation.json">Results</a> · <a href="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html">Kenneth French Data Library</a></p></footer>
</main></body></html>
"""
