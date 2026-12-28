#!/usr/bin/env python3
"""The real window on a real Mac: python3 tests/mac.py ./curlew

tests/e2e.py covers what Curlew does; this covers src/mac/window.m: keys, the menu, pixels, files and leaving.
"""
import http.server, os, subprocess, sys, tempfile, threading, time, unittest

PROGRAM = os.path.abspath(sys.argv.pop(1))
LETTERS = dict(a=0, s=1, d=2, f=3, h=4, z=6, c=8, v=9, b=11, e=14, r=15, t=17, i=34, o=31, p=35, k=40, n=45, m=46)
CODES = {"Enter": 36, "Tab": 48, "Escape": 53, "Back": 51, "Left": 123, "Right": 124}


class Echo(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")


class Mac(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = tempfile.mkdtemp()
        source = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mac_hand.m")
        subprocess.run(["clang", "-fobjc-arc", "-dynamiclib", source, "-framework", "AppKit", "-framework", "IOSurface", "-o", cls.tools + "/hand.dylib"], check=True)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Echo)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.host = f"127.0.0.1:{server.server_port}"

    def setUp(self):
        self.home = tempfile.mkdtemp()
        os.makedirs(self.home + "/requests")
        with open(self.home + "/requests/a.req", "w") as f: f.write("GET https://x.dev/a\n")
        os.mkfifo(self.home + "/hand")
        env = {**os.environ, "CURLEW_UPDATES": "off", "CURLEW_HOME": self.home, "HOME": self.home, "CURLEW_HAND": self.home + "/hand", "DYLD_INSERT_LIBRARIES": self.tools + "/hand.dylib"}
        env.pop("CURLEW_X11", None)
        self.program = subprocess.Popen([PROGRAM, "window", "a"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.hand = open(self.home + "/hand", "w")
        self.addCleanup(self.stop)
        self.wait_for(lambda: self.do("pixel", 5, 5).startswith("ff"), "the first picture")

    def stop(self):
        self.program.kill()
        self.program.communicate()
        self.hand.close()

    def do(self, *words):
        self.assertIsNone(self.program.poll(), "the window is gone")
        self.hand.write("\t".join(map(str, words)) + "\n")
        self.hand.flush()
        return self.program.stdout.readline().strip()

    def key(self, name, mods=""): self.do("key", CODES.get(name, LETTERS.get(name, 50)), "" if name in CODES else name, mods)

    def wait_for(self, check, what):
        for _ in range(500):
            try:
                if check(): return
            except OSError: pass
            time.sleep(0.01)
        self.fail(f"Never happened: {what}")

    def saved(self, name="a"):
        with open(f"{self.home}/requests/{name}.req") as f: return f.read()

    def test_keys_and_menu(self):
        self.do("type", "ığşİ€")
        self.key("Left", "cmd")   # To the start of the line
        self.key("Right", "cmd")  # and to its end
        self.do("type", "z")
        self.key("s", "cmd")
        self.wait_for(lambda: self.saved() == "GET https://x.dev/aığşİ€z\n", "the typed letters in the file")
        self.key("n", "cmd")
        self.wait_for(lambda: self.do("title") == "Curlew", "a new request")

    def test_sets_a_variable(self):
        self.key("v", "cmd,alt")
        self.do("type", "host")
        self.key("Enter")
        self.do("type", "http://x")
        self.key("Escape")
        def text():
            with open(self.home + "/env/dev.env") as f: return f.read()
        self.wait_for(lambda: text() == "host = http://x\n", "the variable in a new environment")
        self.key("s", "cmd")
        self.wait_for(lambda: self.saved() == "GET https://x.dev/a{{host}}\n", "the variable in the address")

    def test_keys_reach_their_own_command(self):
        look = lambda: [self.do("pixel", x, y) for y in (16, 64, 111, 136, 186, 336, 474, 722) for x in range(8, 1190, 23)]
        # Shift and Option make other commands of the same letter
        for name, mods in (("b", "cmd"), ("s", "cmd,shift"), ("h", "cmd,shift"), ("e", "cmd"), ("e", "cmd,shift"), ("c", "cmd,alt"), ("d", "cmd,shift"), ("p", "cmd"), ("p", "cmd,alt"), ("r", "cmd,alt")):
            before = look()
            self.key(name, mods)
            self.wait_for(lambda: look() != before, f"{mods} {name}")
            time.sleep(0.2)
            self.key("Escape")
            time.sleep(0.05)
        self.key("s", "cmd,shift")
        self.do("type", "copy")
        self.key("Enter")
        self.wait_for(lambda: self.saved("copy"), "a second file")

    def test_brings_in_a_file(self):
        with open(self.home + "/c.json", "w") as f: f.write('{"info": {"name": "Shop"}, "item": [{"name": "all", "request": {"method": "GET", "url": "https://x.dev/all"}}]}')
        self.do("drop", self.home + "/c.json")
        self.wait_for(lambda: os.path.exists(self.home + "/requests/Shop/all.req") and self.saved("Shop/all") == "GET https://x.dev/all\n", "the request from the dropped file")
        for mods, panel in (("cmd", "OpenPanel"), ("cmd,shift", "SavePanel")):
            self.key("o", mods)
            self.wait_for(lambda: panel in self.do("sheet"), panel)
            self.do("sheet", "end")
            self.wait_for(lambda: self.do("sheet") == "none", "the panel to go")

    def test_sends(self):
        self.key("n", "cmd")
        self.do("type", self.host + "/hello")
        self.key("Enter")
        log = lambda: subprocess.run([PROGRAM, "history"], env={**os.environ, "CURLEW_HOME": self.home, "HOME": self.home}, capture_output=True, text=True).stdout
        self.wait_for(lambda: "/hello" in log(), "the request in the history")

    def test_picture_follows_size_and_theme(self):
        dark = self.do("pixel", 5, 5)
        self.key("d", "cmd,shift")
        self.wait_for(lambda: self.do("pixel", 5, 5)[:8] != dark[:8], "the light theme")
        self.do("size", 900, 600)
        self.wait_for(lambda: self.do("pixel", 5, 5).endswith("900x600"), "a picture of the new size")
        self.assertEqual(self.do("pixel", 890, 590)[:2], "ff")

    def test_button_in_the_corner_hides_the_answer(self):
        self.do("size", 1200, 760)
        self.wait_for(lambda: self.do("pixel", 5, 5).endswith("1200x760"), "a picture of the new size")
        gap = lambda: [self.do("pixel", x, 300) for x in range(640, 740)]
        before = gap()
        self.do("click", 1168, 110)
        self.wait_for(lambda: len(set(gap())) == 1, "the answer to go")
        self.do("click", 1168, 110)  # It stayed where it was
        self.wait_for(lambda: gap() == before, "the answer to come back")

    def test_hears_about_files(self):
        self.do("size", 1200, 760)  # A Mac remembers the last one, which can be too narrow for the list
        self.wait_for(lambda: self.do("pixel", 5, 5).endswith("1200x760"), "a picture of the new size")
        rows = lambda: [self.do("pixel", x, y) for y in (106, 110, 114) for x in range(60, 250, 3)]
        self.assertEqual(len(set(rows())), 1, "nothing under the first request yet")
        with open(self.home + "/requests/b.req", "w") as f: f.write("GET https://x.dev/b\n")
        self.wait_for(lambda: len(set(rows())) > 1, "the new file in the list")

    def test_tabs_in_the_title_bar(self):
        with open(self.home + "/requests/b.req", "w") as f: f.write("GET https://x.dev/b\n")
        self.key("p", "cmd")
        self.do("type", "b")
        self.wait_for(lambda: (self.key("Enter"), self.do("title") == "b - Curlew")[1] or (self.key("Escape"), self.key("p", "cmd"), self.do("type", "b"))[0], "the second tab")
        self.do("click", 200, 16)
        self.wait_for(lambda: self.do("title") == "a - Curlew", "the first tab after a click")
        self.do("drag", 200, 16, 420, 16)
        self.do("click", 200, 16)
        self.wait_for(lambda: self.do("title") == "b - Curlew", "the tab that is first now")
        self.do("middle", 200, 16)
        self.wait_for(lambda: self.do("title") == "a - Curlew", "the other tab")
        self.assertIsNone(self.program.poll())
        if os.environ.get("CURLEW_PICTURE"): self.do("save", os.environ["CURLEW_PICTURE"])

    def test_leaves(self):
        self.do("type", "x")
        self.do("quit")
        time.sleep(0.7)
        self.assertIsNone(self.program.poll(), "it left with unsaved changes")
        self.do("type", "d")  # Don't save
        self.assertEqual(self.program.wait(5), 0)


if __name__ == "__main__":
    unittest.main()
