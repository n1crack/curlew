#!/usr/bin/env python3
"""Makes src/win/icon.ico, the icon of the Windows program, from the drawings in docs/assets. Needs Pillow.

Reads only what those two files use: rounded rectangles, moved and scaled groups, and paths with M, L, C, A and Z in absolute coordinates.
"""
import math, os, re, xml.etree.ElementTree as xml
from PIL import Image, ImageChops, ImageDraw

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MORE = 8  # Drawn this many times larger, then made smaller, which smooths the edges


def arc(x0, y0, r, large, sweep, x1, y1):
    """Points of an SVG arc of a circle."""
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy)
    r = max(r, d / 2)
    h = math.sqrt(max(r * r - d * d / 4, 0)) * (1 if large != sweep else -1)
    cx, cy = (x0 + x1) / 2 - h * dy / d, (y0 + y1) / 2 + h * dx / d
    a, b = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    if sweep and b < a: b += 2 * math.pi
    if not sweep and b > a: b -= 2 * math.pi
    return [(cx + r * math.cos(a + (b - a) * i / 64), cy + r * math.sin(a + (b - a) * i / 64)) for i in range(1, 65)]


def shapes(path):
    """The outlines of a path, as lists of points."""
    words = re.findall(r"[A-Za-z]|-?\d*\.?\d+", path)
    out, at, i, command = [], (0, 0), 0, ""
    def take(n):
        nonlocal i
        i += n
        return [float(w) for w in words[i - n:i]]
    while i < len(words):
        if words[i].isalpha():
            command = words[i]
            i += 1
        far = at if command.islower() else (0, 0)
        c = command.upper()
        if c == "Z": continue
        if c == "M":
            x, y = take(2)
            at = (x + far[0], y + far[1])
            out.append([at])
            command = "l" if command == "m" else "L"
        elif c == "L":
            x, y = take(2)
            at = (x + far[0], y + far[1])
            out[-1].append(at)
        elif c == "C":
            n = take(6)
            p = [at] + [(n[j] + far[0], n[j + 1] + far[1]) for j in (0, 2, 4)]
            for s in range(1, 33):
                t = s / 32
                w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                out[-1].append((sum(a * q[0] for a, q in zip(w, p)), sum(a * q[1] for a, q in zip(w, p))))
            at = p[3]
        elif c == "A":
            rx, _, _, large, sweep, x, y = take(7)
            to = (x + far[0], y + far[1])
            out[-1] += arc(*at, rx, large != 0, sweep != 0, *to)
            at = to
        else: raise SystemExit(f"{command} isn't known here")
    return out


def draw(file, size):
    root = xml.parse(file).getroot()
    k = size * MORE / float(root.get("viewBox").split()[2])
    picture = Image.new("RGBA", (size * MORE,) * 2)
    parts = []
    for e in root:
        if not e.tag.endswith("}g"): parts.append((e, 0, 0, k))
        else:
            x, y, by = map(float, re.fullmatch(r"translate\(([\d.]+) ([\d.]+)\) scale\(([\d.]+)\)", e.get("transform")).groups())
            parts += [(inner, x * k, y * k, k * by) for inner in e]
    for e, left, top, k in parts:
        mask = Image.new("1", picture.size)
        if e.tag.endswith("rect"):
            x, y, w, h, r = (float(e.get(n) or 0) * k for n in ("x", "y", "width", "height", "rx"))
            ImageDraw.Draw(mask).rounded_rectangle((x, y, x + w - 1, y + h - 1), r, 1)
        else:
            for points in shapes(e.get("d")):  # Where two outlines overlap there's a hole
                one = Image.new("1", picture.size)
                ImageDraw.Draw(one).polygon([(left + x * k, top + y * k) for x, y in points], 1)
                mask = ImageChops.logical_xor(mask, one)
        picture.paste(e.get("fill"), mask=mask)
    return picture.resize((size, size), Image.Resampling.BOX)


pictures = [draw("docs/assets/icon-small.svg" if s <= 32 else "docs/assets/icon.svg", s) for s in (256, 128, 64, 48, 40, 32, 24, 20, 16)]
pictures[0].save("src/win/icon.ico", sizes=[p.size for p in pictures], append_images=pictures[1:])
