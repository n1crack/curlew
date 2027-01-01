#!/usr/bin/env python3
"""Draws docs/assets/bench-*.svg from the results of `bench/run.py --out FOLDER`.

    python3 bench/chart.py FOLDER/medians.json docs/assets
"""
import json, sys

NAMES = {"curlew": "Curlew", "curl": "curl", "wget": "wget", "xh": "xh", "curlie": "curlie", "http": "HTTPie", "restish": "Restish", "newman": "Newman (Postman)", "bru": "Bruno CLI"}
THEMES = {
    "light": {"bg": "#FBF8F1", "text": "#13201D", "mute": "#5C6B66", "line": "#E2D8C3", "own": "#C9820F", "other": "#A9B1AB"},
    "dark": {"bg": "#0F1917", "text": "#EDE6D6", "mute": "#9BA8A1", "line": "#2C3D38", "own": "#E9A932", "other": "#55665F"},
}
CHARTS = {"time": ("ms", "Time for one GET request", "ms"), "memory": ("mb", "Peak memory for one GET request", "MB")}


def show(v): return f"{v:,.0f}" if v >= 100 else f"{v:.1f}"


def draw(rows, title, unit, t):
    left, full, step, top = 160, 480, 34, 70
    high = max(v for _, v in rows)
    h = top + step * len(rows) + 16
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {h}" role="img" font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
         f'<title>{title}: ' + ", ".join(f"{NAMES[n]} {show(v)} {unit}" for n, v in rows) + "</title>",
         f'<rect width="760" height="{h}" rx="12" fill="{t["bg"]}"/>',
         f'<text x="24" y="38" font-size="18" font-weight="650" fill="{t["text"]}">{title}</text>',
         f'<text x="736" y="38" font-size="13" text-anchor="end" fill="{t["mute"]}">{unit}, lower is better</text>',
         f'<path d="M{left} {top - 6}V{h - 16}" stroke="{t["line"]}"/>']
    for i, (n, v) in enumerate(rows):
        y, w, own = top + i * step, max(full * v / high, 1.5), n == "curlew"
        r = min(4, w / 2)
        o.append(f'<text x="{left - 12}" y="{y + 15}" font-size="14" text-anchor="end" font-weight="{700 if own else 400}" fill="{t["text"]}">{NAMES[n]}</text>')
        o.append(f'<path d="M{left} {y}h{w - r:.1f}a{r:.1f} {r:.1f} 0 0 1 {r:.1f} {r:.1f}v{20 - 2 * r:.1f}a{r:.1f} {r:.1f} 0 0 1 -{r:.1f} {r:.1f}h-{w - r:.1f}z" fill="{t["own" if own else "other"]}"/>')
        o.append(f'<text x="{left + w + 10:.1f}" y="{y + 15}" font-size="14" font-weight="{700 if own else 400}" fill="{t["text"]}">{show(v)}</text>')
    return "\n".join(o + ["</svg>\n"])


data = json.load(open(sys.argv[1]))["get"]
for key, (field, title, unit) in CHARTS.items():
    rows = sorted(((n, r[field]) for n, r in data.items()), key=lambda x: x[1])
    for theme, colors in THEMES.items():
        open(f"{sys.argv[2]}/bench-{key}-{theme}.svg", "w").write(draw(rows, title, unit, colors))

# The same numbers as Markdown tables, on standard output
everything = json.load(open(sys.argv[1]))
TITLES = {"get": "GET, small JSON", "post": "POST, small JSON", "start": "Start and exit (`--version`)", "big": "GET, 50 MB to `/dev/null`", "pretty": "GET, 1 MB of JSON, formatted and coloured in a terminal"}
for case, title in TITLES.items():
    print(f"\n### {title}\n\n| | Time | Peak memory | CPU time | Runs |\n|---|---:|---:|---:|---:|")
    for n, r in sorted(everything[case].items(), key=lambda x: x[1]["ms"]):
        b = "**" if n == "curlew" else ""
        print(f"| {b}{NAMES[n]}{b} | {b}{show(r['ms'])} ms{b} | {b}{show(r['mb'])} MB{b} | {show(r['cpu_ms'])} ms | {r['runs']} |")
print(f"\nMCP server: {everything['mcp']['idle_mb']:.1f} MB, {everything['mcp']['call_ms']:.2f} ms")
