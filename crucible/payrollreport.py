"""Self-contained, print-friendly report for the pinned BLS sample."""
from collections import Counter
from html import escape


def render(audit: dict) -> str:
    c = audit["comparable"]
    p = audit["paired"]
    rows = audit["reversals"]
    down = Counter(x["month"][:4] for x in rows if x["first"] > 0)
    years = " and ".join(y for y in sorted(down) if down[y] == 3)
    period = [r for r in rows if r["month"] >= "2016-01"]
    last = [r for r in rows if r["month"] == "2025-08"][0]
    releases = ("09052025", "11202025", "12162025")
    dates = ("Sep 5", "Nov 20", "Dec 16")
    timeline = "".join(
        f'<a href="https://www.bls.gov/news.release/archives/empsit_{url}.htm">'
        f'{date}<b>{last[key]*1000:+,}</b>{key.title()} estimate</a>'
        for date, url, key in zip(dates, releases, ("first", "second", "third")))
    bands = "".join(
        f'<tr><th scope="row">±{r["width"]:,}k</th><td>{r["deferred"]}</td>'
        f'<td>{r["months"]}</td><td>{r["reversals"]}</td>'
        f'<td>{r["reversals"]/r["months"]:.2%}</td></tr>' for r in audit["sensitivity"])
    table = "".join(
        f'<tr><th scope="row">{escape(x["month"])}</th><td>{x["first"]:+,}</td>'
        f'<td>{x["second"]:+,}</td><td><strong>{x["third"]:+,}</strong></td></tr>'
        for x in reversed(rows))
    bars = "".join(
        f'<div class="row"><span>{escape(k)}</span><meter min="0" max="10" '
        f'aria-label="Reversals per 100" value="{100*v["reversals"]/v["months"]}"></meter>'
        f'<span>{v["reversals"]} / {v["months"]} · {v["reversals"]/v["months"]:.1%}</span></div>'
        for k, v in audit["periods"].items())
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>When a jobs gain becomes a loss | Crucible</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#faf8f3;color:#132f39;font:17px/1.56 system-ui,sans-serif;font-variant-numeric:tabular-nums}}
main{{max-width:780px;margin:auto;padding:28px clamp(16px,5vw,42px) 60px}}
header,section,footer{{border-top:1px solid #96a5a2;padding:22px 0}}header{{border-top:5px solid}}
small,footer{{font-size:.86rem}}small{{font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#84541d}}
h1,h2,b{{font-family:Georgia,serif;line-height:1.07;font-weight:400;letter-spacing:-.035em;margin:.4em 0}}
h1{{font-size:clamp(2.4rem,7vw,4.7rem)}}h2{{font-size:clamp(1.65rem,4vw,2.3rem)}}p{{margin:.7em 0}}a{{color:#065e61;text-underline-offset:3px}}
.path{{display:grid;grid-template-columns:repeat(3,1fr);margin:20px 0;background:#11373c}}
.path a{{padding:16px 5px;color:#fff;text-align:center;font-size:clamp(.64rem,2.25vw,.9rem);text-decoration:none}}
.path a:hover,.path a:focus{{text-decoration:underline}}b{{font-size:clamp(1.25rem,5vw,2.6rem);display:block;color:#ffdda1}}
.row{{display:grid;grid-template-columns:auto 1fr auto;align-items:center;gap:9px;padding:.25em 0;font-size:clamp(.71rem,2.7vw,.94rem)}}
meter{{width:100%;min-width:0;height:1.4em}}table{{width:100%;border-collapse:collapse;font-size:clamp(.72rem,2.7vw,.98rem)}}
th,td{{padding:7px 2px;text-align:right;border-bottom:1px solid #d5d9d5}}th:first-child{{text-align:left}}
caption{{text-align:left;margin:16px 0 5px}}td strong{{color:#85401d}}summary{{cursor:pointer;padding:12px 0;font-weight:700}}
@media print{{section{{break-inside:avoid}}.path a,.path b{{color:#111}}tr{{break-inside:avoid}}}}
</style></head><body><main>
<header><small>Crucible &nbsp; / &nbsp; U.S. payrolls &nbsp; / &nbsp; 1979–2025</small>
<h1>When a jobs gain<br>becomes a loss</h1>
<p>In <strong>{c["gain_to_loss"]} months</strong> the first estimate showed a gain and the third showed a loss.
Three were in 2025. Only two payroll years had three such reversals in the available data, {years}.</p>
<p>The opposite happened {c["loss_to_gain"]} times. Across {c["months"]} comparable months,
<strong>{c["reversals"]} changed direction</strong>. The third estimate can still change in later benchmarks.</p></header>
<section><small>One month, three releases</small><h2>What did we know about August 2025?</h2>
<p>The Bureau of Labor Statistics published these estimates on three different dates in 2025. Open any number to check the original release.</p>
<div class="path">{timeline}</div>
<p>A simulation that uses the last value for the first announcement turns a reported gain into a loss before anyone could see the revision. The reference month alone cannot tell you which number was available.</p></section>
<section><small>Replication &nbsp; / &nbsp; 2016–25</small><h2>Why one count is three and another is four</h2>
<p>The <a href="https://www.vertexdataconsulting.com/research/payroll-revision-reversals">Vertex study</a>
and the <a href="https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ">Philadelphia Fed archive</a>
yield three reversals in 116 comparable months. The BLS table agrees on every shared classification and adds July, August and September 2025.</p>
<p>Only August reverses. That brings the BLS count to <strong>{len(period)} of 119</strong>.
October has no first-column value in either source. This is a coverage difference. Three numerical differences in early 2020 leave the signs unchanged.</p></section>
<section><small>Time and uncertainty</small><h2>What if we use the second estimate?</h2>
<p>For {p["months"]} months all three values were available and nonzero. The first opposed the third {p["first_opposite"]} times, the second {p["second_opposite"]} times.
Of the first {p["first_opposite"]}, {len(p["first_only"])} had switched by the second estimate and {len(p["both"])} still disagreed.
One new disagreement appeared in May 1999. A later estimate requires waiting for another release.</p>
<p>The sample design changed in 2003. These bars show the share of comparable months with opposite signs, from 0 to 10%.</p>{bars}
<p>Economic conditions and survey methods also changed. The difference cannot isolate the effect of the redesign.</p></section>
<section><small>Sensitivity</small><h2>How many calls would we give up?</h2>
<p>Skip a month if the initial change falls inside the specified band, including its edges.
A 50,000-job band sets aside 20 reversals, 44 stable directions and one flat month. It still leaves 11 reversals.</p>
<table><caption>First vs third, among retained months</caption><thead><tr><th>Band</th><th>Skipped</th>
<th>Kept</th><th>Flips</th><th>Share</th></tr></thead><tbody>{bands}</tbody></table>
<p>These cutoffs describe the same historical data. They do not identify an optimal trading rule.</p></section>
<section><small>Data ledger</small><h2>All {len(rows)} strict reversals</h2>
<table><caption>Monthly change in thousands of jobs, seasonally adjusted</caption>
<thead><tr><th>Month</th><th>First</th><th>Second</th><th>Third</th></tr></thead><tbody>{table}</tbody></table></section>
<footer><strong>How to count.</strong> Multiply first by third and count negative products. August 2011 went from zero to +104,000.
A positive versus nonpositive flag changes {audit["positive_flag_changes"]} times. March and April 2003 lack comparable data. October 2025 lacks a first-column estimate.
The table prints a September 2023 second-to-third revision of −34,000 while the displayed values imply −35,000. We use the estimates directly.
<p>Source · <a href="{audit["source"]}">BLS Current Employment Statistics</a>. This audit measures revisions to published estimates, not trading performance or actual job gains and losses.</p></footer>
</main></body></html>
"""
