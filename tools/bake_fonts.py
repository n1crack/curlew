#!/usr/bin/env python3
"""Draws the window's fonts and logo once, so the program needs no font code: writes src/window/glyphs.blood.

    pip install freetype-py fonttools brotli pillow
    python3 tools/bake_fonts.py FOLDER_WITH_WOFF2_FILES

Fonts: Inter and JetBrains Mono, both under the SIL Open Font License 1.1 (tools/fonts).

Every face comes in five sizes, for screens at 100%, 125%, 150%, 175% and 200%. One face is deflated, and inside, little-endian:
    u8 line height, u8 baseline, u16 glyph count
    per glyph, sorted: u16 code point, u8 advance, u8 width, u8 height, i8 left, u8 top, u8 0, u32 offset
    pixels: 4-bit coverage, rows padded to whole bytes, high half first
"""
import base64, io, pathlib, struct, sys, zlib
import freetype
from fontTools.ttLib import TTFont

LATIN = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x218, 0x219, 0x21A, 0x21B, 0x1E9E]
SYMBOLS = [0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC, 0x20BA, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212, 0xFFFD]
OTHERS = [*range(0x384, 0x3CF), *range(0x400, 0x460)]
STEPS = (100, 125, 150, 175, 200)
# name, file, size, line, fixed cell, characters
FACES = [
    ("MONO", "JetBrainsMono-Regular.woff2", 14, 22, 8, LATIN + SYMBOLS + OTHERS + [*range(0x2500, 0x2580)]),
    ("TEXT", "Inter-Regular.woff2", 14, 20, 0, LATIN + SYMBOLS),
    ("BOLD", "Inter-SemiBold.woff2", 14, 20, 0, LATIN + SYMBOLS),
    ("SMALL", "Inter-Regular.woff2", 12, 16, 0, LATIN + SYMBOLS),
    ("LARGE", "Inter-SemiBold.woff2", 22, 28, 0, LATIN + SYMBOLS),
]


def plain(path):
    """FreeType reads the plain font; tabular digits replace the usual ones where the font has them."""
    font = TTFont(path)
    font.flavor = None
    names = font.getBestCmap()
    if "Inter" in path.name:
        for rec in font["GSUB"].table.FeatureList.FeatureRecord if "GSUB" in font else []:
            if rec.FeatureTag != "tnum": continue
            for i in rec.Feature.LookupListIndex:
                for sub in font["GSUB"].table.LookupList.Lookup[i].SubTable:
                    sub = getattr(sub, "ExtSubTable", sub)
                    for digit in range(0x30, 0x3A):
                        new = getattr(sub, "mapping", {}).get(names[digit])
                        for table in font["cmap"].tables:
                            if new and digit in table.cmap: table.cmap[digit] = new
            break
    out = io.BytesIO()
    font.save(out)
    out.seek(0)
    return out


def bake(path, size, line, cell, chars):
    face = freetype.Face(plain(path))
    face.set_char_size(round(size * 64))  # At 72 dpi a point is a pixel
    up, down = face.size.ascender / 64, -face.size.descender / 64
    base = round((line - (up + down)) / 2 + up)
    glyphs, pixels = [], bytearray()
    for code in sorted(set(chars)):
        if not face.get_char_index(code): continue
        face.load_char(chr(code), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_LIGHT)
        slot, bitmap = face.glyph, face.glyph.bitmap
        advance = cell or round(slot.linearHoriAdvance / 65536)
        rows, top, left, width = bitmap.rows, base - slot.bitmap_top, slot.bitmap_left, bitmap.width
        first = max(0, -top)
        rows, top = max(0, min(rows - first, line - max(top, 0))), max(top, 0)
        glyphs.append(struct.pack("<HBBBbBBI", code, advance, width, rows, left, top, 0, len(pixels)))
        for y in range(first, first + rows):
            row = [min(15, (v * 15 + 127) // 255) for v in bitmap.buffer[y * bitmap.pitch:y * bitmap.pitch + width]]
            if width % 2: row.append(0)
            pixels += bytes(a << 4 | b for a, b in zip(row[::2], row[1::2]))
    return struct.pack("<BBH", line, base, len(glyphs)) + b"".join(glyphs) + pixels


def flat(path):
    """An SVG path as polygons."""
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path
    pen, shapes = RecordingPen(), []
    parse_path(path, pen)
    for step, pts in pen.value:
        if step == "moveTo": shapes.append([pts[0]])
        elif step == "lineTo": shapes[-1].append(pts[0])
        elif step in ("curveTo", "qCurveTo"):
            a, *rest = [shapes[-1][-1], *pts]
            n = len(rest)
            for i in range(1, 25):
                t, u = i / 24, 1 - i / 24
                w = (u**3, 3 * u * u * t, 3 * u * t * t, t**3) if n == 3 else (u * u, 2 * u * t, t * t)
                shapes[-1].append(tuple(sum(k * q[j] for k, q in zip(w, (a, *rest))) for j in (0, 1)))
    return shapes


def mark(sizes):
    """The bird from docs/assets/mark.svg: `a` is the head and `b` the bill at the first size, then `c`, `d`..."""
    from PIL import Image, ImageChops, ImageDraw
    import re
    svg = (here / "docs/assets/mark.svg").read_text()
    bill, head = re.findall(r' d="([^"]+)"', svg)
    glyphs, pixels, code = [], bytearray(), ord("a")
    for size in sizes:
        for path in (head, bill):
            scale = size * 8 / 460
            mask = Image.new("1", (size * 8, size * 8))
            for shape in flat(path):
                one = Image.new("1", mask.size)
                ImageDraw.Draw(one).polygon([((x - 26) * scale, (y - 29) * scale) for x, y in shape], fill=1)
                mask = ImageChops.logical_xor(mask, one)
            grey = mask.convert("L").resize((size, size), Image.BOX).tobytes()
            glyphs.append(struct.pack("<HBBBbBBI", code, size, size, size, 0, 0, 0, len(pixels)))
            for y in range(size):
                row = [(v * 15 + 127) // 255 for v in grey[y * size:(y + 1) * size]]
                if size % 2: row.append(0)
                pixels += bytes(a << 4 | b for a, b in zip(row[::2], row[1::2]))
            code += 1
    return struct.pack("<BBH", sizes[0], 0, len(glyphs)) + b"".join(glyphs) + pixels


def packed(data):
    squeeze = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.b64encode(squeeze.compress(data) + squeeze.flush()).decode()


here = pathlib.Path(__file__).resolve().parent.parent
out = ["/// The window's fonts, drawn by tools/bake_fonts.py. Don't edit.", "namespace curlew.window", ""]
for name, file, size, line, cell, chars in FACES:
    for by in STEPS:
        data = packed(bake(pathlib.Path(sys.argv[1]) / file, size * by / 100, line * by // 100, cell * by // 100, chars))
        print(f"{name}_{by}: {len(data)} characters")
        out.append(f'const FACE_{name}_{by}: str = "{data}"')
for by in STEPS: out.append(f'const FACE_MARK_{by}: str = "{packed(mark([24 * by // 100, 38 * by // 100]))}"')
(here / "src/window/glyphs.blood").write_text("\n".join(out) + "\n")
