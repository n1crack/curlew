"""A pretend X display for one window: it keeps the picture and types and clicks like a person.

Only what src/window/x11.blood uses. Nothing appears on a real screen, so tests run anywhere.
"""
import os, shutil, socket, struct, subprocess, tempfile, threading, time, zlib

SHIFT, CTRL, ALT, ALTGR = 1, 4, 8, 0x80
NAMED = {"Enter": 0xFF0D, "Tab": 0xFF09, "Escape": 0xFF1B, "Back": 0xFF08, "Delete": 0xFFFF, "Left": 0xFF51, "Up": 0xFF52, "Right": 0xFF53, "Down": 0xFF54,
         "Home": 0xFF50, "PageUp": 0xFF55, "PageDown": 0xFF56, "End": 0xFF57, "F1": 0xFFBE, "F2": 0xFFBF, "F3": 0xFFC0, "F6": 0xFFC3}
TURKISH = {"ı": 0x2B9, "ğ": 0x2BB, "ş": 0x1BA, "İ": 0x2A9}


class Screen:
    def __init__(self, program, *args, env=None, size=(1200, 760), settings=""):
        self.folder = tempfile.mkdtemp()
        self.path = self.folder + "/display"
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(self.path)
        self.listener.listen(1)
        self.size, self.pixels, self.frames, self.bytes = size, bytearray(size[0] * size[1] * 4), 0, 0
        self.settings = settings.encode()
        self.atoms, self.titles, self.offered, self.clipboard = {}, [], None, ""
        self.lock, self.changed = threading.Lock(), time.monotonic()
        # Every character gets its own key; column 1 is Shift, column 4 is AltGr
        self.keys = [[c, 0, c, 0, 0] for c in NAMED.values()] + [[TURKISH.get(c, ord(c)), 0, 0, 0, 0] for c in map(chr, [*range(32, 127), *map(ord, "ığşİçöü")])]
        self.column = {}
        self.program = subprocess.Popen([program, "window", *args], env={**os.environ, **(env or {}), "DISPLAY": self.path, "CURLEW_X11": "1", "DBUS_SESSION_BUS_ADDRESS": (env or {}).get("DBUS_SESSION_BUS_ADDRESS", ""), "CURLEW_UPDATES": (env or {}).get("CURLEW_UPDATES", "off"), "XAUTHORITY": "/nonexistent"}, stderr=subprocess.PIPE)
        self.listener.settimeout(10)
        self.peer, _ = self.listener.accept()
        threading.Thread(target=self.serve, daemon=True).start()

    def take(self, n):
        out = b""
        while len(out) < n:
            part = self.peer.recv(min(n - len(out), 1 << 20))
            if not part: raise EOFError
            out += part
        return out

    def serve(self):
        try:
            _, _, _, name, data, _ = struct.unpack("<HHHHHH", self.take(12))
            self.take((name + 3) // 4 * 4 + (data + 3) // 4 * 4)
            screen = struct.pack("<IIIIIHHHHHHIBBBB", 1, 2, 0, 0, 0, 3840, 2160, 500, 300, 1, 1, 33, 0, 0, 24, 0)
            rest = struct.pack("<IIIIHHBBBBBBBBxxxx", 0, 0x200000, 0x1FFFFF, 0, 4, 65535, 1, 1, 0, 0, 32, 32, 8, 8 + len(self.keys) - 1) + b"fake" + struct.pack("<BBBxxxxx", 24, 32, 32) + screen
            self.peer.sendall(struct.pack("<BxHHH", 1, 11, 0, len(rest) // 4) + rest)
            self.count = 0
            while True:
                op, small, words = struct.unpack("<BBH", self.take(4))
                body = self.take(words * 4 - 4)
                self.count += 1
                self.handle(op, small, body)
        except (EOFError, OSError): pass

    def reply(self, small, fixed, extra=b""):
        extra += bytes(-len(extra) % 4)
        self.peer.sendall(struct.pack("<BBHI", 1, small, self.count & 0xFFFF, len(extra) // 4) + fixed.ljust(24, b"\0") + extra)

    def event(self, kind, small, body): self.peer.sendall((struct.pack("<BBH", kind, small, 0) + body).ljust(32, b"\0"))

    def handle(self, op, small, body):
        if op == 1:
            self.window, _, _, _, w, h = struct.unpack("<IIhhHH", body[:16])
            with self.lock: self.size, self.pixels = (w, h), bytearray(w * h * 4)
        elif op == 8:
            self.event(22, 0, struct.pack("<IIIhhHHH", self.window, self.window, 0, 0, 0, *self.size, 0))
            self.event(12, 0, struct.pack("<IHHHHH", self.window, 0, 0, *self.size, 0))
        elif op == 16:
            name = body[4:4 + struct.unpack("<H", body[:2])[0]].decode()
            self.atoms[name] = 100 + len(self.atoms)
            self.reply(0, struct.pack("<I", self.atoms[name]))
        elif op == 18:
            window, name, kind, form, count = struct.unpack("<IIIBxxxI", body[:20])
            if name == 39: self.titles.append(body[20:20 + count].decode())
            if window == 77: self.offered = body[20:20 + count * form // 8]
        elif op == 20:
            data = self.settings if struct.unpack("<I", body[4:8])[0] == 23 else self.clipboard.encode()
            self.reply(8, struct.pack("<III", self.atoms.get("UTF8_STRING", 31), 0, len(data)), data)
        elif op == 22: self.owned = True
        elif op == 24: self.event(31, 0, struct.pack("<IIIII", 0, self.window, self.atoms["CLIPBOARD"], self.atoms["UTF8_STRING"], self.atoms["CURLEW"]))
        elif op == 72:
            w, h, x, y = struct.unpack("<HHHH", body[8:16])
            with self.lock:
                for i in range(h): self.pixels[((y + i) * self.size[0] + x) * 4:((y + i) * self.size[0] + x + w) * 4] = body[20 + i * w * 4:20 + (i + 1) * w * 4]
                self.frames, self.bytes, self.changed = self.frames + 1, self.bytes + len(body), time.monotonic()
        elif op == 101:
            first, count = body[0], body[1]
            self.reply(5, b"", b"".join(struct.pack("<5I", *k) for k in self.keys[first - 8:first - 8 + count]))

    # -------------------------------------------------------- a person

    def settle(self, quiet=0.06, most=10):
        """Waits until the picture has stopped changing."""
        end = time.monotonic() + most
        while time.monotonic() < end and (not self.frames or time.monotonic() - self.changed < quiet): time.sleep(0.005)

    def key(self, name, state=0):
        sym = NAMED.get(name) or TURKISH.get(name) or ord(name)
        code = 8 + next(i for i, k in enumerate(self.keys) if k[0] == sym)
        self.changed = time.monotonic()
        self.event(2, code, struct.pack("<IIIIhhhhHBx", 1, 1, self.window, 0, 0, 0, 0, 0, state, 1))

    def type(self, text):
        for c in text: self.key({"\n": "Enter", "\t": "Tab"}.get(c, c))
        self.settle()

    def press(self, *names):
        """press("Ctrl", "p")"""
        state = sum({"Ctrl": CTRL, "Shift": SHIFT, "Alt": ALT}.get(n, 0) for n in names[:-1])
        self.key(names[-1], state)
        self.settle()

    def point(self, kind, x, y, button=0): self.event(kind, button, struct.pack("<IIIIhhhhHBx", 1, 1, self.window, 0, 0, 0, x, y, 0, 1))

    def click(self, x, y, button=1):
        self.changed = time.monotonic()
        for kind in (4, 5): self.point(kind, x, y, button)
        self.settle()

    def move(self, x, y):
        self.point(6, x, y)
        self.settle()

    def resize(self, w, h):
        with self.lock: self.size, self.pixels, self.changed = (w, h), bytearray(w * h * 4), time.monotonic()
        self.event(22, 0, struct.pack("<IIIhhHHH", self.window, self.window, 0, 0, 0, w, h, 0))
        self.settle()

    def copied(self):
        """What the window offers on the clipboard."""
        self.offered = None
        self.event(30, 0, struct.pack("<IIIIII", 0, self.window, 77, self.atoms["CLIPBOARD"], self.atoms["UTF8_STRING"], 500))
        for _ in range(400):
            if self.offered is not None: return self.offered.decode()
            time.sleep(0.005)

    def pixel(self, x, y):
        with self.lock: b, g, r, _ = self.pixels[(y * self.size[0] + x) * 4:(y * self.size[0] + x) * 4 + 4]
        return f"#{r:02x}{g:02x}{b:02x}"

    def png(self, path):
        w, h = self.size
        with self.lock: px = bytes(self.pixels)
        rows = bytearray()
        for y in range(h):
            row = px[y * w * 4:(y + 1) * w * 4]
            out = bytearray(w * 3)
            out[0::3], out[1::3], out[2::3] = row[2::4], row[1::4], row[0::4]
            rows += b"\0" + out
        part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        with open(path, "wb") as f: f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(bytes(rows), 9)) + part(b"IEND", b""))

    def close(self):
        """Closes the window like its close button does. Gives the exit code."""
        if self.program.stderr.closed: return self.program.returncode
        if self.program.poll() is None:
            try: self.event(33, 32, struct.pack("<III", self.window, self.atoms["WM_PROTOCOLS"], self.atoms["WM_DELETE_WINDOW"]))
            except OSError: pass
        try: self.program.wait(0.7)
        except subprocess.TimeoutExpired: self.type("d")  # It asks about work that isn't saved
        try: code = self.program.wait(5)
        except subprocess.TimeoutExpired: self.program.kill(); code = "stuck"
        self.errors = self.program.stderr.read().decode()
        self.program.stderr.close()
        for s in (self.peer, self.listener): s.close()
        shutil.rmtree(self.folder)
        return code
