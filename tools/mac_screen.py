"""The real Mac window for tools/screenshot.py and tools/demo.py, moved by the tests' hand (tests/mac_hand.m)."""
import os, subprocess, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LETTERS = dict(d=2, f=3, k=40, n=45, p=35)
CODES = {"Enter": 36, "Tab": 48, "Escape": 53}


class MacScreen:
    def __init__(self, program, *args, env, size):
        self.folder = tempfile.mkdtemp()
        subprocess.run(["clang", "-fobjc-arc", "-dynamiclib", ROOT + "/tests/mac_hand.m", "-framework", "AppKit", "-framework", "IOSurface", "-o", self.folder + "/hand.dylib"], check=True)
        os.mkfifo(self.folder + "/hand")
        env = {**os.environ, "HOME": self.folder, "CURLEW_UPDATES": "off", "CURLEW_HAND": self.folder + "/hand", "DYLD_INSERT_LIBRARIES": self.folder + "/hand.dylib", **env}
        self.program = subprocess.Popen([program, "window", *args], env=env, stdout=subprocess.PIPE, text=True)
        self.hand = open(self.folder + "/hand", "w")
        while not self.do("pixel", 5, 5).startswith("ff"): time.sleep(0.02)
        self.do("size", *size)
        while not self.do("pixel", 5, 5).endswith("%dx%d" % size): time.sleep(0.02)

    def do(self, *words):
        self.hand.write("\t".join(map(str, words)) + "\n")
        self.hand.flush()
        return self.program.stdout.readline().strip()

    def type(self, text): self.do("type", text)

    def press(self, *keys):
        mods = ",".join({"Ctrl": "cmd", "Shift": "shift"}[k] for k in keys[:-1])
        self.do("key", CODES.get(keys[-1], LETTERS.get(keys[-1])), "" if keys[-1] in CODES else keys[-1], mods)

    def pixels(self, scale=1):
        """The picture once it stays the same, as BGRA, and its size."""
        old = None
        for _ in range(100):
            time.sleep(0.04)
            size = tuple(map(int, self.do("shot", self.folder + "/shot", scale).split()))
            with open(self.folder + "/shot", "rb") as f: now = f.read()
            if now == old: break
            old = now
        return now, size

    def png(self, path):
        px, (w, h) = self.pixels(2)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-i", "-", "-frames:v", "1", path], input=px, check=True)

    def close(self):
        self.program.kill()
        self.program.communicate()
