#!/usr/bin/env python3
"""Films the window for the README: tools/demo.py ./curlew. Needs Pillow.

The real program on the tests' pretend display. Keys are pressed at a person's pace; the answers' speed is the program's own.
"""
import os, runpy, sys, tempfile, time
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/tests")
from screen import Screen
shop = runpy.run_path(ROOT + "/tools/screenshot.py", run_name="shop")

with tempfile.TemporaryDirectory() as folder:
    home, host = shop["fill"](folder)
    s = Screen(os.path.abspath(sys.argv[1]), "--env", "dev", env={"CURLEW_HOME": home}, size=(1200, 700))
    film = []

    def shot(ms):
        s.settle()
        film.append((Image.frombuffer("RGB", s.size, bytes(s.pixels), "raw", "BGRX", 0, 1), ms))

    def type(text, ms=70):
        for c in text:
            s.type(c)
            shot(ms)

    def press(*keys, ms=700):
        s.press(*keys)
        if keys == ("Enter",): time.sleep(0.2)
        shot(ms)

    shot(1200)
    press("Ctrl", "p", ms=600)
    type("add")
    press("Enter", ms=1300)
    press("Enter", ms=2200)
    press("Ctrl", "f", ms=500)
    type("cup")
    press("Enter", ms=1600)
    press("Ctrl", "n", ms=700)
    type("{{host}}/orders customer=ada", 60)
    press("Tab", ms=600)
    type("gift:=true", 60)
    press("Enter", ms=2400)
    press("Ctrl", "k", ms=1800)
    press("Escape", ms=500)
    print("closed with", s.close(), s.errors)

# One palette for all frames, so nothing flickers
sheet = Image.new("RGB", (1200, 700 * 4))
for i, at in enumerate((0, len(film) // 3, len(film) * 2 // 3, len(film) - 2)): sheet.paste(film[at][0], (0, 700 * i))
palette = sheet.quantize(128, dither=Image.Dither.NONE)
frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f, _ in film]
out = ROOT + "/docs/assets/demo.gif"
frames[0].save(out, save_all=True, append_images=frames[1:], duration=[ms for _, ms in film], loop=0, optimize=False, disposal=1)
print(os.path.getsize(out), "bytes,", sum(ms for _, ms in film) / 1000, "seconds")
