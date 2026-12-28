#!/usr/bin/env python3
"""Films the window for the README: tools/demo.py ./curlew. Needs ffmpeg.

The real program on the tests' pretend display. Keys are pressed at a person's pace; the answers' speed is the program's own.
"""
import os, runpy, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/tests")
from screen import Screen
shop = runpy.run_path(ROOT + "/tools/screenshot.py", run_name="shop")

with tempfile.TemporaryDirectory() as folder:
    home, host = shop["fill"](folder)
    s = Screen(os.path.abspath(sys.argv[1]), "--env", "dev", env={"CURLEW_HOME": home}, size=(1200, 760))
    film = []

    def shot(ms):
        s.settle()
        film.append((bytes(s.pixels), ms))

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

# Every frame is held for a number of 50ths of a second; one palette for all of them, so nothing flickers
out = ROOT + "/docs/assets/demo.gif"
raw = b"".join(pixels * max(ms // 20, 1) for pixels, ms in film)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", "%dx%d" % s.size, "-r", "50", "-i", "-",
                "-vf", "mpdecimate=hi=1:lo=1:frac=0,split[a][b];[a]palettegen=128:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", "-fps_mode", "vfr", out], input=raw, check=True)
print(os.path.getsize(out), "bytes,", sum(ms for _, ms in film) / 1000, "seconds")
