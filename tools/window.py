#!/usr/bin/env python3
"""Measures the window at rest: tools/window.py ./curlew

On the tests' pretend display: the time to its first picture, then memory and processor time while it waits. Fails over the
budget in docs/ROADMAP.md.
"""
import os, statistics, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/tests")
from screen import Screen

ps = lambda what, pid: subprocess.run(["ps", "-o", what + "=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
first, memory = [], []
with tempfile.TemporaryDirectory() as home:
    for _ in range(15):
        start = time.perf_counter()
        s = Screen(os.path.abspath(sys.argv[1]), env={"CURLEW_HOME": home})
        while not s.frames: time.sleep(0.0002)
        first.append((time.perf_counter() - start) * 1000)
        s.settle()
        time.sleep(0.5)
        memory.append(int(ps("rss", s.program.pid)) / 1024)
        if len(first) == 15:
            before = ps("time", s.program.pid)
            time.sleep(5)
            still = before == ps("time", s.program.pid)
        s.close()
print(f"First picture {statistics.median(first):.1f} ms, memory {statistics.median(memory):.1f} MB, {'no' if still else 'SOME'} processor time while it waits")
sys.exit(statistics.median(memory) > 40 or not still)
