"""A self-contained, script-free view of the synthetic controls."""
from html import escape

LABELS = {
    "trailing_max": ("Maximum absolute return so far", "Clean rule. No future observations enter the denominator."),
    "next_return": ("Next month’s return", "The rule reads a return that has not happened yet."),
    "full_sample_max": ("Full-sample maximum absolute return", "A shuffle preserves the largest absolute return. Removing later months can change it."),
    "next_volatility": ("Next month’s volatility indicator", "The shuffle keeps the volatility series intact."),
    "next_rate": ("Next month’s rate", "The shuffle keeps the interest-rate series intact."),
    "misdated_input": ("Input dated too early", "Both tests inherit the wrong date. Check the actual release time separately."),
}

STYLE = """
*{box-sizing:border-box}body{background:#f6f6f0;color:#172c2c;margin:0;font:16px/1.5 system-ui,sans-serif}
main{max-width:900px;padding:clamp(18px,5vw,56px);margin:auto}
header{border-top:5px solid;margin-bottom:32px}h1{font-size:clamp(34px,6.8vw,62px);line-height:1;letter-spacing:-.05em;margin:30px 0 18px;text-wrap:balance}
h2{font-size:20px;margin:32px 0 6px;letter-spacing:-.03em}p{max-width:65ch;margin:6px 0 12px}
small,code,.number{font:600 13px/1.5 ui-monospace,monospace;font-variant-numeric:tabular-nums}
small{display:block;letter-spacing:.09em;text-transform:uppercase;margin-top:12px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #ccd3ce;padding:12px 6px;text-align:right}
tr>*:first-child{text-align:left;padding-left:0}thead th{font-size:13px;color:#48645d}
td{white-space:nowrap}.yes,.miss,.ok{display:inline-block;padding:4px 8px;border-radius:5px;font-weight:650}
.yes{background:#d3eee0;color:#0d533c}.miss{background:#ffe6cd;color:#873500}.ok{color:#3f5553}
section{margin:24px 0;border-left:4px solid #147255;padding:4px 0 4px 16px}
section h2{margin-top:0}summary{cursor:pointer;padding:14px 0;font-weight:650}summary:focus-visible{outline:3px solid #147255}
details{border-top:1px solid #adbeb6}details p{font-size:15px}details table{font-size:14px;background:white}
.scroll{overflow-x:auto;margin-bottom:18px}code{overflow-wrap:anywhere}
footer{margin-top:36px;border-top:2px solid;padding-top:16px;font-size:14px;color:#40534e}
@media(max-width:520px){td,th{font-size:13px;padding:10px 3px}.yes,.miss,.ok{padding:3px 4px}main{padding:16px}small{font-size:11px}}
@media print{body{background:white}main{padding:0}tr,section{break-inside:avoid}}
"""


def _count(n, total, clean):
    state = "ok" if clean else "yes" if n == total else "miss"
    return f'<td><span class="{state}">{n} / {total}</span></td>'


def _detail(row):
    change = row["first_prefix_change"]
    values = [row["seed"], row["through"], "Yes" if row["shuffle_changed"] else "No"]
    if change:
        values.extend([change["date"], f'{change["full"]:.6f}', f'{change["truncated"]:.6f}'])
    else:
        values.extend(["No change", "–", "–"])
    return "<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in values) + "</tr>"


def render_controls(report, rows):
    """Render only the named synthetic fixtures. Each detail shows one paired replay."""
    matrix, panels = [], []
    for case, (name, explanation) in LABELS.items():
        tally = report["cases"][case]
        size, clean = tally["comparisons"], case == "trailing_max"
        matrix.append(f'<tr><th scope="row">{name}</th>'
                      + _count(tally["shuffle"], size, clean)
                      + _count(tally["prefix"], size, clean) + "</tr>")
        data = "".join(_detail(r) for r in rows if r["case"] == case)
        panels.append(f"""<details><summary>{name}</summary><p>{explanation}</p>
<div class="scroll" tabindex="0" role="region" aria-label="{name} comparisons">
<table><thead><tr><th>Seed</th><th>Cutoff</th><th>Shuffle changed?</th>
<th>First changed target</th><th>Full</th><th>Cut off</th></tr></thead>
<tbody>{data}</tbody></table></div></details>""")
    example = next(r for r in rows if r["case"] == "full_sample_max")
    diff = example["first_prefix_change"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Crucible · Timing controls</title><style>{STYLE}</style></head>
<body><main><header><small>Crucible &nbsp; / &nbsp; Synthetic timing audit</small>
<h1>Which tests catch future data?</h1>
<p>Shuffle later returns or remove all later data. Compare what the strategy
would have decided by each cutoff. The two checks catch different mistakes.</p></header>
<h2>Changed comparisons</h2>
<p>Only the first rule is clean. For the remaining five, a change exposes a planted error.
A zero means the test missed it.</p>
<table aria-label="Changed comparisons by timing check"><thead><tr><th>Decision input</th>
<th>Shuffle</th><th>Cut off</th></tr></thead><tbody>{''.join(matrix)}</tbody></table>
<section><h2>One decision, two different weights</h2>
<p>In panel {example['seed']}, the largest absolute return in the full sample gives a target of <b>{diff['full']:.3%}</b>
on {escape(diff['date'])}. Stop the history at {escape(example['through'])} and the same target
becomes <b>{diff['truncated']:.3%}</b>. Shuffling preserves the maximum, hiding the error.</p></section>
<h2>Inspect the comparisons</h2>
<p>Each row pairs both tests on the same synthetic history. The last three columns
show the first target that changed when the future was removed. Values are weights
in decimal units, rounded for display. The checks use the original precision.</p>
{''.join(panels)}
<h2>What still gets through?</h2>
<p>A value recorded one month early survives both tests. Verify when each input
was actually available using an independent release log and <code>python -m crucible.availability releases.csv</code>.</p>
<footer>Ten simulated histories, three cutoffs each. The counts reuse the same histories.
They cannot measure market performance or establish that real inputs are correctly dated.
<p>Rebuild with <code>python -m crucible.controls --html timing.html</code> in a fresh path.</p></footer>
</main></body></html>
"""
