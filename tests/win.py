"""Drives the real window on Windows: py tests\\win.py curlew.exe

Keys and clicks are posted to Curlew's window alone, and its key state is set through Windows, so nothing reaches another
program. A window does appear on the screen for a moment. The clipboard's text is put back at the end.
"""
import ctypes as c, ctypes.wintypes as w, http.server, json, os, shutil, struct, subprocess, sys, tempfile, threading, time, unittest, zlib

PROGRAM = os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else os.path.abspath("curlew.exe")
user, gdi, kernel = c.WinDLL("user32"), c.WinDLL("gdi32"), c.WinDLL("kernel32")
c.WinDLL("user32").SetProcessDpiAwarenessContext(c.c_void_p(-4))
LONG = c.c_ssize_t
user.SendMessageW.argtypes = user.PostMessageW.argtypes = [w.HWND, w.UINT, c.c_size_t, LONG]
user.GetDC.restype, user.GetDC.argtypes, user.ReleaseDC.argtypes = w.HDC, [w.HWND], [w.HWND, w.HDC]
user.PrintWindow.argtypes = [w.HWND, w.HDC, w.UINT]
gdi.CreateCompatibleDC.restype, gdi.CreateCompatibleDC.argtypes = w.HDC, [w.HDC]
gdi.CreateCompatibleBitmap.restype, gdi.CreateCompatibleBitmap.argtypes = w.HBITMAP, [w.HDC, c.c_int, c.c_int]
gdi.SelectObject.restype, gdi.SelectObject.argtypes = w.HGDIOBJ, [w.HDC, w.HGDIOBJ]
gdi.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, c.c_void_p, c.c_void_p, w.UINT]
gdi.DeleteObject.argtypes, gdi.DeleteDC.argtypes = [w.HGDIOBJ], [w.HDC]
user.FindWindowExW.restype, user.FindWindowExW.argtypes = w.HWND, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
user.GetClipboardData.restype = w.HANDLE
user.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
kernel.GlobalLock.restype, kernel.GlobalLock.argtypes = c.c_void_p, [w.HANDLE]
kernel.GlobalUnlock.argtypes = [w.HANDLE]
kernel.GlobalAlloc.restype, kernel.GlobalAlloc.argtypes = w.HANDLE, [w.UINT, c.c_size_t]

KEYS = {"Enter": 0x0D, "Tab": 9, "Escape": 0x1B, "Back": 8, "Delete": 0x2E, "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28, "Home": 0x24, "End": 0x23, "F1": 0x70, "F2": 0x71}
SHIFT, CTRL, ALT = 0x10, 0x11, 0x12


def clipboard(text=None):
    for _ in range(50):
        if user.OpenClipboard(None): break
        time.sleep(0.02)
    try:
        if text is None:
            block = user.GetClipboardData(13)
            if not block: return None
            got = c.wstring_at(kernel.GlobalLock(block))
            kernel.GlobalUnlock(block)
            return got
        data = text.encode("utf-16-le") + b"\0\0"
        block = kernel.GlobalAlloc(2, len(data))
        c.memmove(kernel.GlobalLock(block), data, len(data))
        kernel.GlobalUnlock(block)
        user.EmptyClipboard()
        user.SetClipboardData(13, block)
    finally: user.CloseClipboard()


def tops():
    """Windows of any Curlew that runs."""
    found, h = [], None
    while h := user.FindWindowExW(None, w.HWND(h), "Curlew", None): found.append(h)
    return found


class Window:
    def __init__(self, *args, env=None):
        started = time.perf_counter()
        self.program = subprocess.Popen([PROGRAM, "window", *args], env={**os.environ, "CURLEW_UPDATES": "off", **(env or {})}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=8)
        self.at, limit = None, time.time() + 10
        while not self.at and time.time() < limit and self.program.poll() is None:
            self.at = self.find("Curlew")
            time.sleep(0.001)
        if not self.at: raise AssertionError(f"no window: {self.program.poll()} {self.program.stderr.read() if self.program.poll() is not None else ''}")
        hidden = w.DWORD(1)
        while hidden.value and time.time() < limit:
            c.WinDLL("dwmapi").DwmGetWindowAttribute(w.HWND(self.at), 14, c.byref(hidden), 4)
            time.sleep(0.0005)
        self.first = (time.perf_counter() - started) * 1000
        self.thread = user.GetWindowThreadProcessId(w.HWND(self.at), None)

    def find(self, kind):
        found = []
        @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        def look(h, _):
            pid, name = w.DWORD(), c.create_unicode_buffer(64)
            user.GetWindowThreadProcessId(w.HWND(h), c.byref(pid))
            user.GetClassNameW(w.HWND(h), name, 64)
            if pid.value == self.program.pid and name.value == kind and user.IsWindowVisible(w.HWND(h)): found.append(h)
            return True
        user.EnumWindows(look, 0)
        return found[0] if found else None

    def send(self, what, a=0, b=0): return user.SendMessageW(self.at, what, a, b)

    def key(self, name, *mods):
        """One key, with the state of Shift, Ctrl and Alt that a person would make."""
        state = (c.c_ubyte * 256)()
        for m in mods: state[m] = 0x80
        vk = KEYS.get(name) or (ord(name.upper()) if name.isalnum() else user.VkKeyScanW(ord(name)) & 0xff)
        me = kernel.GetCurrentThreadId()
        user.AttachThreadInput(me, self.thread, True)
        user.SetKeyboardState(state)
        self.send(0x104 if ALT in mods and CTRL not in mods else 0x100, vk, 1 | user.MapVirtualKeyW(vk, 0) << 16)
        user.SetKeyboardState((c.c_ubyte * 256)())
        user.AttachThreadInput(me, self.thread, False)

    def type(self, text):
        # Someone who works on this computer meanwhile can hold Ctrl, and what comes with Ctrl isn't text
        me = kernel.GetCurrentThreadId()
        user.AttachThreadInput(me, self.thread, True)
        for unit in struct.unpack(f"<{len(text.encode('utf-16-le')) // 2}H", text.encode("utf-16-le")):
            user.SetKeyboardState((c.c_ubyte * 256)())
            self.send(0x102, unit, 1)
        user.AttachThreadInput(me, self.thread, False)

    def click(self, x, y, button=1):
        at = y << 16 | x
        self.send(0x200, 0, at)
        self.send({1: 0x201, 3: 0x204}[button], {1: 1, 3: 2}[button], at)
        self.send({1: 0x202, 3: 0x205}[button], 0, at)

    def size(self):
        r = w.RECT()
        user.GetClientRect(w.HWND(self.at), c.byref(r))
        return r.right, r.bottom

    def title(self):
        text = c.create_unicode_buffer(256)
        user.GetWindowTextW(w.HWND(self.at), text, 256)
        return text.value

    def picture(self):
        """What the window shows, as rows of blue, green, red, unused."""
        wide, high = self.size()
        screen = user.GetDC(None)
        dc, bits = gdi.CreateCompatibleDC(screen), gdi.CreateCompatibleBitmap(screen, wide, high)
        old = gdi.SelectObject(dc, bits)
        user.PrintWindow(self.at, dc, 3)
        gdi.SelectObject(dc, old)
        head, out = struct.pack("<IiiHHIIiiII", 40, wide, -high, 1, 32, 0, 0, 0, 0, 0, 0), c.create_string_buffer(wide * high * 4)
        gdi.GetDIBits(dc, bits, 0, high, out, c.create_string_buffer(head), 0)
        gdi.DeleteObject(bits); gdi.DeleteDC(dc); user.ReleaseDC(None, screen)
        return wide, high, out.raw

    def png(self, path):
        wide, high, p = self.picture()
        rows = b"".join(b"\0" + bytes(v for i in range(y * wide * 4, (y + 1) * wide * 4, 4) for v in (p[i + 2], p[i + 1], p[i])) for y in range(high))
        part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        with open(path, "wb") as f: f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))

    def close(self):
        if self.program.poll() is None:
            user.PostMessageW(self.at, 0x10, 0, 0)
            try: self.program.wait(3)
            except subprocess.TimeoutExpired: self.program.kill(); self.program.wait()
        self.program.stdout.close(); self.program.stderr.close()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        body = json.dumps({"path": self.path, "hello": "world"}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        self.server.sent = self.rfile.read(int(self.headers["Content-Length"])); self.do_GET()


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.at = f":{cls.server.server_port}"
        cls.had = clipboard()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        if cls.had is not None: clipboard(cls.had)

    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        with open(self.home + "/window", "w") as f: f.write("view = text\n")

    def open(self, *args):
        self.w = Window(*args, env={"CURLEW_HOME": self.home})
        self.addCleanup(self.w.close)
        return self.w

    def wait_for(self, check, what, seconds=5):
        limit = time.time() + seconds
        while time.time() < limit:
            got = check()
            if got: return got
            time.sleep(0.02)
        self.w.png(os.path.join(tempfile.gettempdir(), "curlew-test.png"))
        self.fail(f"never happened: {what}")

    def saved(self, name="a"):
        try:
            with open(f"{self.home}/requests/{name}.req", encoding="utf-8") as f: return f.read()
        except OSError: return ""

    def history(self):
        try:
            with open(self.home + "/history.jsonl") as f: return f.read()
        except OSError: return ""

    def test_types_sends_and_copies(self):
        s = self.open()
        s.type(self.at + "/şğı/😀")
        s.key("Enter")
        self.wait_for(lambda: '"status":200' in self.history().replace(" ", ""), "an answer")
        time.sleep(0.2)
        s.key("b", CTRL, SHIFT)
        self.wait_for(lambda: "world" in (clipboard() or ""), "the answer in the clipboard")
        self.assertIn("/%C5%9F%C4%9F%C4%B1/%F0%9F%98%80", clipboard())
        s.key("l", CTRL)
        s.key("a", CTRL)
        clipboard("example.com/one\r\n")
        s.key("v", CTRL)
        s.key("Enter", CTRL)
        s.key("c", CTRL, SHIFT)
        self.wait_for(lambda: "example.com/one" in (clipboard() or "") and "curl" in clipboard(), "the address that was pasted")

    def test_picture_follows_size_and_theme(self):
        with open(self.home + "/window", "a") as f: f.write("theme = dark\n")
        s = self.open()
        wide, high, p = s.picture()
        dark = p[(high // 2 * wide + wide - 20) * 4 + 1]
        self.assertLess(dark, 90)
        user.SetWindowPos(w.HWND(s.at), None, 0, 0, 1000, 700, 6)
        self.wait_for(lambda: any(s.picture()[2][-4000:]), "a picture to the last row")
        s.key("d", CTRL, SHIFT)
        self.wait_for(lambda: s.picture()[2][(s.size()[1] // 2 * s.size()[0] + s.size()[0] - 20) * 4 + 1] > 180, "light colours")
        user.SetWindowPos(w.HWND(s.at), None, 0, 0, 100, 100, 6)
        self.assertGreater(s.size()[0], 500)

    def test_title_bar_holds_the_tabs(self):
        s = self.open()
        r = w.RECT()
        k = max(4, min(8, (user.GetDpiForWindow(w.HWND(s.at)) + 12) // 24)) / 4
        def at(x, y):
            user.GetWindowRect(w.HWND(s.at), c.byref(r))
            p = w.POINT(int(x), int(y)); user.ClientToScreen(w.HWND(s.at), c.byref(p))
            return p.y << 16 | p.x & 0xffff
        wide = s.size()[0]
        spots = {"the bird": (20 * k, 18 * k), "a tab": (150 * k, 18 * k), "beside the tabs": (wide // 2 + 100 * k, 18 * k), "below": (300 * k, 60 * k), "the top edge": (400 * k, 1),
                 "minimize": (wide - 115 * k, 18 * k), "maximize": (wide - 69 * k, 18 * k), "close": (wide - 23 * k, 18 * k)}
        want = {"the bird": 2, "a tab": 1, "beside the tabs": 2, "below": 1, "the top edge": 12, "minimize": 8, "maximize": 9, "close": 20}
        self.wait_for(lambda: s.send(0x84, 0, at(*spots["a tab"])) == 1, "the place of the tabs")
        self.assertEqual({n: s.send(0x84, 0, at(*p)) for n, p in spots.items()}, want)
        # The system has no title bar of its own above
        user.GetWindowRect(w.HWND(s.at), c.byref(r))
        top = w.POINT(0, 0); user.ClientToScreen(w.HWND(s.at), c.byref(top))
        self.assertEqual(top.y, r.top)
        def press(name, code): s.send(0xa1, code, at(*spots[name])); s.send(0xa2, code, at(*spots[name]))
        press("maximize", 9)
        self.assertTrue(user.IsZoomed(w.HWND(s.at)))
        top = w.POINT(0, 0); user.ClientToScreen(w.HWND(s.at), c.byref(top))
        info = (w.DWORD * 10)(40)
        user.GetMonitorInfoW(w.HANDLE(user.MonitorFromWindow(w.HWND(s.at), 2)), info)
        self.assertGreaterEqual(top.y, c.c_int(info[6]).value)
        press("maximize", 9)
        self.assertFalse(user.IsZoomed(w.HWND(s.at)))
        s.send(0xa1, 20, at(*spots["close"])); s.send(0xa2, 2, at(*spots["beside the tabs"]))  # Let go beside it
        self.assertIsNone(s.program.poll())
        press("close", 20)
        self.wait_for(lambda: s.program.poll() == 0, "the end")

    def test_hears_about_files(self):
        s = self.open()
        before = s.picture()[2]
        os.makedirs(self.home + "/requests/team", exist_ok=True)
        with open(self.home + "/requests/team/ping.req", "w") as f: f.write("GET https://example.com/ping\n")
        self.wait_for(lambda: s.picture()[2] != before, "the new request in the list")

    def test_menu_opens_and_closes(self):
        s = self.open()
        wide, _ = s.size()
        user.PostMessageW(s.at, 0x201, 1, 24 << 16 | 80)
        user.PostMessageW(s.at, 0x202, 0, 24 << 16 | 80)
        user.PostMessageW(s.at, 0x204, 2, 300 << 16 | 100)
        user.PostMessageW(s.at, 0x205, 0, 300 << 16 | 100)
        self.wait_for(lambda: s.find("#32768"), "a menu")
        user.PostMessageW(w.HWND(s.find("#32768")), 0x100, 0x1B, 1)
        self.wait_for(lambda: not s.find("#32768"), "the menu gone")

    def test_asks_for_a_file(self):
        s = self.open()
        s.key("o", CTRL)
        ask = self.wait_for(lambda: s.find("#32770"), "the window for choosing a file")
        user.PostMessageW(ask, 0x111, 2, 0)
        self.wait_for(lambda: not s.find("#32770"), "that window gone")

    def test_starts_from_the_menu_without_a_console(self):
        launcher = os.path.join(os.path.dirname(PROGRAM), "curlew-window.exe")
        if not os.path.exists(launcher) or os.path.basename(PROGRAM) != "curlew.exe": self.skipTest("needs both programs in one folder")
        had = tops()
        self.assertEqual(subprocess.run([launcher], env={**os.environ, "CURLEW_HOME": self.home, "CURLEW_UPDATES": "off"}, timeout=5).returncode, 0)
        ours = lambda: [h for h in tops() if h not in had]
        got = self.wait_for(ours, "the window")
        user.PostMessageW(got[0], 0x10, 0, 0)
        self.wait_for(lambda: not ours(), "the window gone")

    def test_updates_and_starts_again(self):
        global PROGRAM
        place = os.path.join(self.home, "bin")
        os.makedirs(place)
        mine = shutil.copy(PROGRAM, os.path.join(place, "curlew.exe"))
        shutil.copy(PROGRAM, os.path.join(place, "new.exe"))
        class Place(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                self.send_response(302 if self.path == "/latest" else 200)
                if self.path == "/latest": self.send_header("Location", "/releases/tag/v99.0.0")
                self.end_headers()
                # Like the real one: a program that runs is renamed, and the new one takes its place
                if self.path == "/install.ps1": self.wfile.write(b"# Installs Curlew\nMove-Item \"$env:CURLEW_BIN\\curlew.exe\" \"$env:CURLEW_BIN\\curlew.exe.old\"\nMove-Item \"$env:CURLEW_BIN\\new.exe\" \"$env:CURLEW_BIN\\curlew.exe\"\n")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Place)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        whole, had = PROGRAM, tops()
        try:
            PROGRAM = mine
            s = Window(env={"CURLEW_HOME": self.home, "CURLEW_UPDATES": f"http://127.0.0.1:{server.server_port}"})
        finally: PROGRAM = whole
        self.addCleanup(s.close)
        self.w = s
        s.type("example.com/kept")
        wide, high = s.size()
        # Beside the button for the commands, however large the screen shows things
        large = user.GetDpiForWindow(w.HWND(s.at)) / 96
        self.wait_for(lambda: "looked = " in open(self.home + "/window").read() if os.path.exists(self.home + "/window") else False, "the daily look")
        time.sleep(0.5)
        s.click(wide - int(150 * large), high - int(15 * large))
        self.wait_for(lambda: os.path.exists(mine + ".old") and not os.path.exists(os.path.join(place, "new.exe")), "the installer", 30)  # PowerShell can take its time
        time.sleep(1)
        s.click(wide - int(150 * large), high - int(15 * large))
        self.assertEqual(s.program.wait(5), 0)
        ours = lambda: [h for h in tops() if h not in had]
        got = self.wait_for(ours, "the new window")
        # It is the new program, and what was typed is there
        pid, path, n = w.DWORD(), c.create_unicode_buffer(1024), w.DWORD(1024)
        user.GetWindowThreadProcessId(w.HWND(got[0]), c.byref(pid))
        kernel.OpenProcess.restype = w.HANDLE
        it = w.HANDLE(kernel.OpenProcess(0x1000, False, pid))
        kernel.QueryFullProcessImageNameW(it, 0, path, c.byref(n))
        kernel.CloseHandle(it)
        self.assertTrue(path.value.lower().endswith("\\bin\\curlew.exe"), path.value)
        with open(self.home + "/drafts", encoding="utf-8") as f: self.assertIn("example.com/kept", f.read())
        user.PostMessageW(got[0], 0x10, 0, 0)
        self.wait_for(lambda: not ours(), "the new window gone")

    def test_rests_and_leaves(self):
        s = self.open()
        s.key("Escape")
        time.sleep(1)
        def spent():
            t = [w.FILETIME() for _ in range(4)]
            kernel.GetProcessTimes(w.HANDLE(int(s.program._handle)), *map(c.byref, t))
            return sum(x.dwLowDateTime for x in t[2:])
        # The real mouse can pass over the window, so one quiet stretch is enough
        for _ in range(6):
            before = spent()
            time.sleep(1.5)
            if spent() == before: break
        else: self.fail("it works while nothing happens")
        s.key("q", CTRL)
        self.assertEqual(s.program.wait(3), 0)


if __name__ == "__main__": unittest.main()
