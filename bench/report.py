#!/usr/bin/env python3
"""Puts the results of `bench/run.py --out FOLDER` into the README, docs/BENCHMARKS.md, the web page and the charts.

    python3 bench/report.py bench/results/2026-12-28

Only tables change. Sentences that quote a number are for a person to check: they are printed at the end.
"""
import json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = {"curlew": "Curlew", "curl": "curl", "wget": "wget", "xh": "xh", "curlie": "curlie", "http": "HTTPie", "restish": "Restish", "newman": "Newman (Postman)", "bru": "Bruno CLI", "true": "*nothing (`/bin/true`)*"}
folder = pathlib.Path(sys.argv[1])
got = json.loads((folder / "medians.json").read_text())


def show(v): return f"{v:,.0f}" if v >= 100 else f"{v:.1f}"


def row(name, cells, plain=0):
    """The last `plain` cells stay in normal weight, even in our own row."""
    bold = lambda i, c: f"**{c}**" if name == "curlew" and i < len(cells) + 1 - plain else c
    return "| " + " | ".join(bold(i, c) for i, c in enumerate([NAMES[name], *cells])) + " |"


def replace(text, after, rows):
    """Swaps the body of the first table that follows `after`."""
    start = text.index(after)
    head = re.compile(r"^\|[-:| ]+\|\n", re.M).search(text, start).end()
    end = text.index("\n\n", head - 1)
    return text[:head] + "\n".join(rows) + text[end:]


def ordered(case, by="ms", of=got): return sorted(of[case].items(), key=lambda item: item[1][by])


page = ROOT / "docs/BENCHMARKS.md"
text = page.read_text()
for heading, case in (("### GET, small JSON", "get"), ("### POST, small JSON", "post"), ("### Start and exit", "start"), ("### GET, 50 MB to `/dev/null`", "big"), ("### GET, 1 MB of JSON", "pretty")):
    text = replace(text, heading, [row(n, [f"{show(v['ms'])} ms", f"{show(v['mb'])} MB", f"{show(v['cpu_ms'])} ms", str(v["runs"])], 2) for n, v in ordered(case)])
if "benchexec" in got:
    b = got["benchexec"]
    cells = lambda n: [f"{show(b[case][n][key])} {unit}" if n in b[case] else "n/a" for key, unit in (("cpu_ms", "ms"), ("mb", "MB")) for case in ("get", "big")]
    text = replace(text, "## The same, measured by BenchExec", [row(n, cells(n)) for n, _ in ordered("get", "cpu_ms", b)])
page.write_text(text)

page = ROOT / "README.md"
cell = lambda n, case, key, unit: f"{show(got[case][n][key])} {unit}" if n in got[case] else "n/a"
wanted = [("get", "ms", "ms"), ("post", "ms", "ms"), ("big", "ms", "ms"), ("pretty", "ms", "ms"), ("get", "mb", "MB"), ("big", "mb", "MB")]
page.write_text(replace(page.read_text(), "| | GET | POST |", [row(n, [cell(n, *w) for w in wanted]) for n, _ in ordered("get")]))

page = ROOT / "docs/index.html"
text = page.read_text()
start, end = text.index("<tbody>") + 7, text.index("      </tbody>")
most = lambda key: max(v[key] for _, v in ordered("get"))  # The longest bar
rows = [f'        <tr{" class=own" if n == "curlew" else ""}><th scope="row">{NAMES[n]}</th><td style="--share:{v["ms"] / most("ms"):.4f}">{show(v["ms"])} ms</td><td style="--share:{v["mb"] / most("mb"):.4f}">{show(v["mb"])} MB</td></tr>\n' for n, v in ordered("get") if n != "curlie"]
page.write_text(text[:start] + "\n" + "".join(rows) + text[end:])

subprocess.run([sys.executable, ROOT / "bench/chart.py", folder / "medians.json", ROOT / "docs/assets"], check=True)
own = lambda case, key: got[case]["curlew"][key]
print("Check the sentences by hand:")
for n in ("curl", "http", "newman"): print(f"  GET against {NAMES[n]}: {got['get'][n]['ms'] / own('get', 'ms'):.1f} times")
print(f"  50 MB: {own('big', 'ms'):.1f} ms, {own('big', 'mb'):.1f} MB   1 MB JSON: {own('pretty', 'ms'):.1f} ms, HTTPie {got['pretty']['http']['ms']:.0f} ms")
print(f"  MCP: {got['mcp']['idle_mb']:.1f} MB, {got['mcp']['call_ms']:.2f} ms per call")
