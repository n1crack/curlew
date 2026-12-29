#!/usr/bin/env python3
"""Measures the window at rest: tools/window.py ./curlew [1600x900]

On the tests' pretend display: the time to its first picture and from a key to its picture, then memory and processor time while it waits. Fails over the
budget in docs/ROADMAP.md.
"""
import os, statistics, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/tests")
from screen import Screen

ps = lambda what, pid: subprocess.run(["ps", "-o", what + "=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
size = tuple(map(int, (sys.argv[2] if len(sys.argv) > 2 else "1200x760").split("x")))
first, keys, memory = [], [], []
with tempfile.TemporaryDirectory() as home:
    for _ in range(15):
        start = time.perf_counter()
        s = Screen(os.path.abspath(sys.argv[1]), env={"CURLEW_HOME": home})
        while not s.frames: time.sleep(0.0002)
        first.append((time.perf_counter() - start) * 1000)
        s.settle()
        if s.size != size:
            s.resize(*size)
            s.settle()
        time.sleep(0.5)
        memory.append(int(ps("rss", s.program.pid)) / 1024)
        if len(first) == 15:
            before = ps("time", s.program.pid)
            time.sleep(5)
            still = before == ps("time", s.program.pid)
            for _ in range(100):
                n, start = s.frames, time.perf_counter()
                s.key("a")
                while s.frames == n: time.sleep(0.00005)
                keys.append((time.perf_counter() - start) * 1000)
                s.settle()
        s.close()
print(f"{size[0]}x{size[1]}: first picture {statistics.median(first):.1f} ms, a key {statistics.median(keys):.2f} ms, memory {statistics.median(memory):.1f} MB (at most {max(memory):.1f}), {'no' if still else 'SOME'} processor time while it waits")
sys.exit(statistics.median(memory) > 40 or not still)
