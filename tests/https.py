#!/usr/bin/env python3
"""HTTPS against servers of every kind, honest ones and others.

    python3 tests/https.py ./curlew

It makes its own certificates with openssl, and puts its own authority in the place of this machine's list for the
program only, in a mount namespace. Without openssl or unshare it's skipped. Nothing outside the temporary folder changes.
"""
import base64, concurrent.futures, http.server, os, random, socket, ssl, subprocess, sys, tempfile, threading, time, unittest

import sockets

sys.argv, PROGRAM = sys.argv[:1] + sys.argv[2:], os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "curlew")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PLACE = "/etc/ssl/certs/ca-certificates.crt"
RUN = ["unshare", "-rm", "sh", "-c", f'mount --bind "$0" {PLACE} && exec "$@"']
SAFE = ["ECDHE-ECDSA-AES128-GCM-SHA256", "ECDHE-ECDSA-AES256-GCM-SHA384", "ECDHE-ECDSA-CHACHA20-POLY1305",
        "ECDHE-RSA-AES128-GCM-SHA256", "ECDHE-RSA-AES256-GCM-SHA384", "ECDHE-RSA-CHACHA20-POLY1305"]
BIG = bytes(range(256)) * 4096 * 3


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    seen = []

    def log_message(self, *_): pass

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Handler.seen.append((self.command, self.path, body, dict(self.headers)))
        self.close_connection = True
        if self.path == "/big": out = BIG
        elif self.path == "/chunked":
            self.send_response(200); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
            for i in range(300): self.wfile.write(b"%x\r\n%s\r\n" % (i + 1, b"y" * (i + 1)))
            return self.wfile.write(b"0\r\n\r\n")
        elif self.path in ("/open", "/cut"):
            self.send_response(200); self.end_headers(); self.wfile.write(b"until the end"); self.wfile.flush()
            if self.path == "/open": self.connection.unwrap()
            return
        elif self.path == "/half":
            self.send_response(200); self.send_header("Content-Length", "100"); self.end_headers(); self.wfile.write(b"half")
            return
        elif self.path == "/events":
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            for i in range(3): self.wfile.write(b"data: %d\n\n" % i); self.wfile.flush(); time.sleep(0.3)
            return
        elif self.path == "/hint":
            self.wfile.write(b"HTTP/1.1 103 Early Hints\r\nLink: </a>\r\n\r\n"); out = b"after a hint"
        else: out = b"%s %d bytes over %s with %s" % (self.command.encode(), len(body), self.connection.version().encode(), self.connection.cipher()[0].encode())
        self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers()
        if self.command != "HEAD": self.wfile.write(out)

    do_POST = do_HEAD = do_PUT = do_GET


class Quiet(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, *_): pass
    def finish_request(self, request, address):
        request.settimeout(5)
        super().finish_request(self.context.wrap_socket(request, server_side=True), address)


def usable():
    try:
        subprocess.run(["openssl", "version"], check=True, capture_output=True)
        with tempfile.NamedTemporaryFile() as f: subprocess.run([*RUN[:-1], RUN[-1], f.name, "true"], check=True, capture_output=True)
        return True
    except (OSError, subprocess.CalledProcessError): return False


@unittest.skipUnless(usable(), "needs openssl, unshare and a list of certificates at " + PLACE)
class Https(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.f = folder.name
        def run(*args): subprocess.run(["openssl", *args], check=True, capture_output=True, cwd=cls.f)
        curve = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"]
        run("req", "-x509", *curve, "-nodes", "-keyout", "ca.key", "-out", "ca.pem", "-days", "30", "-subj", "/CN=Test", "-addext", "keyUsage=critical,keyCertSign")
        def leaf(name, key, names="DNS:localhost,IP:127.0.0.1", when=("-days", "30")):
            run("req", *key, "-nodes", "-keyout", name + ".key", "-out", name + ".csr", "-subj", "/CN=" + name)
            with open(f"{cls.f}/{name}.ext", "w") as f: f.write(f"subjectAltName={names}\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth\n")
            run("x509", "-req", "-in", name + ".csr", "-CA", "ca.pem", "-CAkey", "ca.key", "-set_serial", str(random.getrandbits(60)), "-out", name + ".pem", "-extfile", name + ".ext", *when)
        leaf("rsa", ["-newkey", "rsa:2048"])
        leaf("ec", curve)
        leaf("ec384", [*curve[:3], "ec_paramgen_curve:P-384"])
        leaf("other", curve, "DNS:other.example")
        leaf("old", curve, when=("-not_before", "20200101000000Z", "-not_after", "20210101000000Z"))
        run("req", "-x509", *curve, "-nodes", "-keyout", "self.key", "-out", "self.pem", "-days", "30", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost")

    def server(self, cert="rsa", most="TLSv1_2", least=None, ciphers=None, curve=None, alpn=None):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        c.load_cert_chain(f"{self.f}/{cert}.pem", f"{self.f}/{cert}.key")
        c.set_ciphers((ciphers or "DEFAULT") + ":@SECLEVEL=0")
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            c.minimum_version = getattr(ssl.TLSVersion, least or ("TLSv1_2" if most == "TLSv1_3" else most))
            c.maximum_version = getattr(ssl.TLSVersion, most)
        if curve: c.set_ecdh_curve(curve)
        if alpn: c.set_alpn_protocols(alpn)
        s = Quiet(("127.0.0.1", 0), Handler)
        s.context = c
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        return s.server_port

    def get(self, port, *args, path="/", host="localhost", ca="ca.pem", seconds="8", items=()):
        r = subprocess.run([*RUN, f"{self.f}/{ca}", PROGRAM, *args, "-t", seconds, f"https://{host}:{port}{path}", *items], capture_output=True, timeout=20,
                           env={**os.environ, "CURLEW_HOME": self.f + "/home"})
        return r.returncode, r.stdout, r.stderr.decode()

    def refused(self, port, words, *args, **more):
        code, out, err = self.get(port, *args, **more)
        self.assertEqual((code != 0, out), (True, b""), err)
        self.assertIn(words, err)
        self.assertNotIn("panic", err)

    def between(self, port, change):
        """A stranger on the line. `change(connection, to_client, data)` gives what goes on, or None to hang up."""
        l = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(l.close)
        def carry(n, a, b, back):
            try:
                while data := a.recv(65536):
                    data = change(n, back, data)
                    if data is None: break
                    b.sendall(data)
            except OSError: pass
            for s in (a, b):
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass
        def serve():
            n = 0
            while True:
                try: a, _ = l.accept()
                except OSError: return
                b = socket.create_connection(("127.0.0.1", port))
                for args in ((n, a, b, False), (n, b, a, True)): threading.Thread(target=carry, args=args, daemon=True).start()
                n += 1
        threading.Thread(target=serve, daemon=True).start()
        return l.getsockname()[1]

    def test_every_safe_cipher(self):
        for name in SAFE:
            with self.subTest(name):
                code, out, err = self.get(self.server("ec" if "ECDSA" in name else "rsa", ciphers=name))
                self.assertEqual((code, out), (0, b"GET 0 bytes over TLSv1.2 with " + name.encode()), err)

    def test_every_curve_and_a_larger_key(self):
        for curve in ("X25519", "prime256v1", "secp384r1"):
            with self.subTest(curve): self.assertEqual(self.get(self.server(curve=curve))[0], 0)
        self.assertEqual(self.get(self.server("ec384"))[0], 0)
        self.assertEqual(self.get(self.server("ec"), host="127.0.0.1")[0], 0)
        self.assertEqual(self.get(self.server("ec", alpn=["h2", "http/1.1"]))[0], 0)

    def test_newer_is_better(self):
        self.assertIn(b"over TLSv1.3", self.get(self.server("ec", most="TLSv1_3"))[1])

    def test_bodies_of_every_kind(self):
        port = self.server()
        self.assertEqual(self.get(port, path="/big")[1], BIG)
        self.assertEqual(self.get(port, path="/chunked")[1], b"y" * (300 * 301 // 2))
        self.assertEqual(self.get(port, path="/open")[1], b"until the end")
        self.assertEqual(self.get(port, path="/hint")[1], b"after a hint")
        self.assertEqual(self.get(port, path="/events")[1], b"data: 0\n\ndata: 1\n\ndata: 2\n\n")
        self.assertEqual(self.get(port, "HEAD")[0], 0)
        self.assertIn("complete", self.get(port, path="/half")[2])
        self.assertIn("complete", self.get(port, path="/cut")[2])  # No goodbye: anybody could have cut it

    def test_sends_once_and_whole(self):
        Handler.seen.clear()
        with open(self.f + "/up", "wb") as f: f.write(BIG)
        code, out, err = self.get(self.server(), "POST", "-d", f"@{self.f}/up", path="/up?a=b", items=["X-A:1"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(Handler.seen), 1)
        method, path, body, heads = Handler.seen[0]
        self.assertEqual((method, path, body == BIG, heads["X-A"]), ("POST", "/up?a=b", True, "1"))
        self.assertFalse([h for h in heads if "certificate" in h.lower()])

    def test_certificates(self):
        for cert, words in (("other", "for another name"), ("old", "out of date"), ("self", "doesn't know who signed")):
            for most in ("TLSv1_2", "TLSv1_3"):
                with self.subTest(cert, most=most):
                    port = self.server(cert, most=most)
                    Handler.seen.clear()
                    self.refused(port, words)
                    self.assertEqual(Handler.seen, [])
                    code, out, err = self.get(port, "-k")
                    self.assertEqual(code, 0, err)
                    self.assertFalse([h for h in Handler.seen[-1][3] if "certificate" in h.lower()])
        self.refused(self.server("ec"), "doesn't know who signed", ca="self.pem")

    def test_unsafe_servers(self):
        for more in ({"most": "TLSv1_1", "least": "TLSv1"}, {"ciphers": "AES128-GCM-SHA256"}, {"ciphers": "ECDHE-RSA-AES128-SHA256"}, {"ciphers": "DHE-RSA-AES128-GCM-SHA256"}):
            with self.subTest(**more): self.refused(self.server(**more), "neither TLS 1.3 nor a safe kind of TLS 1.2")

    def test_nobody_can_make_it_use_less(self):
        # A stranger turns TLS 1.3 down in the server's name. The server hears about it, and says no
        def lie(n, back, data): return (b"\x15\x03\x03\x00\x02\x02\x46" if back else data) if n == 0 else data
        self.refused(self.between(self.server("ec", most="TLSv1_3"), lie), "keeps it from being used")

    def test_no_changed_byte_gets_through(self):
        port, dice = self.server(ciphers=SAFE[3]), random.Random(7)
        for i in range(24):
            at = dice.randrange(1, 4200)
            passed = [0]
            def flip(n, back, data):
                if n == 0 or not back: return data
                p, passed[0] = passed[0], passed[0] + len(data)
                if p <= at < p + len(data):
                    data = bytearray(data); data[at - p] ^= 1 << dice.randrange(8)
                return bytes(data)
            with self.subTest(at=at):
                code, out, err = self.get(self.between(port, flip), path="/big", seconds="2")
                self.assertNotEqual((code, passed[0] > at), (0, True), "a changed byte was taken")
                self.assertTrue(BIG.startswith(out)); self.assertNotIn("panic", err)

    def test_noise(self):
        # Whatever a server says, it ends with a message
        dice = random.Random(3)
        said = [b"HTTP/1.1 400 Bad Request\r\n\r\n", b"\x16\x03\x03\xff\xff", b"\x16\x03\x03\x00\x04\x02\xff\xff\xff" + bytes(80), b"", b"\x15\x03\x03\x00\x02\x01\x00", *(b"\x16\x03\x03\x00\x40" + dice.randbytes(64) for _ in range(6))]
        for i, noise in enumerate(said):
            def talk(n, back, data): return (b"\x15\x03\x03\x00\x02\x02\x46" if n == 0 else noise or None) if back else data
            port = self.server()
            with self.subTest(i):
                code, out, err = self.get(self.between(port, talk), seconds="2")
                self.assertEqual((code != 0, out), (True, b"")); self.assertTrue(err.startswith("curlew: "), err); self.assertNotIn("panic", err)

    # ------------------------------------------------------------ proxies

    def proxy(self, kind="http", login=b"", answer=None):
        """A proxy that writes down what it was asked for."""
        seen, l = [], socket.create_server(("127.0.0.1", 0))
        self.addCleanup(l.close)
        def read(c, n):
            out = b""
            while len(out) < n:
                part = c.recv(n - len(out))
                if not part: raise OSError
                out += part
            return out
        def pipe(a, b):
            try:
                while data := a.recv(65536): b.sendall(data)
            except OSError: pass
            for s in (a, b):
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass
        def one(c):
            if answer is not None: c.recv(99); c.sendall(answer); return c.close()
            if kind == "http":
                head = b""
                while not head.endswith(b"\r\n\r\n"): head += read(c, 1)
                seen.append(head)
                if login and b"Basic " + base64.b64encode(login) not in head: c.sendall(b"HTTP/1.1 407 No\r\n\r\n"); return c.close()
                method, to = head.split(b" ")[:2]
                to = to.decode()
                if method == b"CONNECT": host, port = to.rsplit(":", 1); s = socket.create_connection(("127.0.0.1", int(port))); c.sendall(b"HTTP/1.1 200 Fine\r\nX: y\r\n\r\n")
                else: s = socket.create_connection(("127.0.0.1", int(to.split("/")[2].rsplit(":", 1)[1]))); s.sendall(head)
            else:
                ways = read(c, read(c, 2)[1])
                if login:
                    if 2 not in ways: c.sendall(b"\5\xff"); return c.close()
                    c.sendall(b"\5\2"); read(c, 1); name = read(c, read(c, 1)[0]); word = read(c, read(c, 1)[0])
                    good = name + b":" + word == login; c.sendall(b"\1" + (b"\0" if good else b"\1"))
                    if not good: return c.close()
                else: c.sendall(b"\5\0")
                how = read(c, 4)[3]
                host = read(c, 4) if how == 1 else read(c, 16) if how == 4 else read(c, read(c, 1)[0])
                port = int.from_bytes(read(c, 2), "big"); seen.append((how, host, port))
                s = socket.create_connection(("127.0.0.1", port)); c.sendall(b"\5\0\0\3\4host\0\1")
            threading.Thread(target=pipe, args=(s, c), daemon=True).start(); pipe(c, s)
        def quiet(c):
            try: one(c)
            except OSError: c.close()
        def serve():
            while True:
                try: c, _ = l.accept()
                except OSError: return
                threading.Thread(target=quiet, args=(c,), daemon=True).start()
        threading.Thread(target=serve, daemon=True).start()
        return l.getsockname()[1], seen

    def plain(self):
        class Bare(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self): out = self.requestline.encode() + b"|" + str(self.headers).encode(); self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Bare)
        threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.shutdown)
        return s.server_port

    def run_it(self, *args, **env):
        done = subprocess.run([PROGRAM, *args], capture_output=True, timeout=20, env={**{k: v for k, v in os.environ.items() if "proxy" not in k.lower()}, "CURLEW_HOME": self.f, **env})
        return done.returncode, done.stdout, done.stderr.decode()

    def test_through_a_proxy(self):
        for kind in ("http", "socks5"):
            for most in ("TLSv1_2", "TLSv1_3"):
                with self.subTest(kind, most=most):
                    port, (way, seen) = self.server("ec", most=most), self.proxy(kind)
                    code, out, err = self.get(port, "-x", f"{kind}://127.0.0.1:{way}", path="/big")
                    self.assertEqual((code, out == BIG), (0, True), err)
                    # Without TLS 1.3 it asks once more
                    self.assertEqual(len(seen), 2 if most == "TLSv1_2" else 1)
                    self.assertIn(b"CONNECT localhost:%d " % port if kind == "http" else (3, b"localhost", port), seen[0] if kind == "http" else seen)

    def test_plain_through_a_proxy(self):
        port = self.plain()
        way, seen = self.proxy()
        code, out, err = self.run_it(f"http://a.test:{port}/x?y", http_proxy=f"127.0.0.1:{way}")
        self.assertEqual(code, 0, err)
        self.assertTrue(seen[0].startswith(b"GET http://a.test:%d/x?y HTTP/1.1\r\nHost: a.test:%d\r\n" % (port, port)), seen)
        self.assertNotIn(b"curlew-", out.lower())
        way, seen = self.proxy("socks5", b"ada:p:w")
        self.assertEqual(self.run_it(f"http://a.test:{port}/x", ALL_PROXY=f"socks5://ada:p%3Aw@127.0.0.1:{way}")[0], 0)
        self.assertEqual(seen, [(3, b"a.test", port)])
        # This machine needs none, unless the request says so. And `none` means none
        self.assertEqual((self.run_it(f"http://localhost:{port}/", http_proxy="127.0.0.1:1")[0], self.run_it(f"http://localhost:{port}/", "-x", "127.0.0.1:1")[0]), (0, 1))
        self.assertEqual(self.run_it(f"http://localhost:{port}/", "-x", "none", http_proxy="127.0.0.1:1")[0], 0)

    def test_proxies_that_say_no(self):
        port = self.server("ec")
        def words(way, url=None): code, out, err = self.get(port, "-x", way, seconds="2"); self.assertEqual((code != 0, out), (True, b"")); self.assertNotIn("secret", err); return err
        way, _ = self.proxy(login=b"ada:right")
        self.assertIn("wants a name and a password", words(f"127.0.0.1:{way}"))
        self.assertIn("doesn't accept the name", words(f"http://ada:secret@127.0.0.1:{way}"))
        way, _ = self.proxy("socks5", login=b"ada:right")
        self.assertIn("wants a name and a password", words(f"socks5://127.0.0.1:{way}"))
        self.assertIn("doesn't accept the name", words(f"socks5://ada:secret@127.0.0.1:{way}"))
        self.assertIn("the proxy 127.0.0.1:1: ", words("127.0.0.1:1"))
        dice = random.Random(5)
        for noise in (b"", b"HTTP/1.1 502 Bad\r\n\r\n", b"HTTP/1.1 200", b"x" * 20000, b"\5", b"\5\0\5\5", b"\5\0\5\0\0\7", b"\4\0", *(dice.randbytes(50) for _ in range(4))):
            for kind in ("http", "socks5"):
                way, _ = self.proxy(answer=noise)
                with self.subTest(kind, noise=noise[:20]): self.assertIn("the proxy 127.0.0.1:", words(f"{kind}://127.0.0.1:{way}"))

    # ------------------------------------------------------------ HTTP/2

    def two(self, cert=None, act=None):
        """A server that speaks only HTTP/2; with `act`, its own way."""
        try: import h2.config, h2.connection, h2.events
        except ImportError: self.skipTest("needs the h2 package")
        l, seen = socket.create_server(("127.0.0.1", 0)), []
        self.addCleanup(l.close)
        context = None
        if cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(f"{self.f}/{cert}.pem", f"{self.f}/{cert}.key"); context.set_alpn_protocols(["h2"])
        def one(c):
            if context: c = context.wrap_socket(c, server_side=True)
            c.settimeout(5)
            k = h2.connection.H2Connection(h2.config.H2Configuration(client_side=False, header_encoding="utf-8")); k.initiate_connection(); c.sendall(k.data_to_send())
            heads, bodies, left = {}, {}, {}
            def more(n):
                while left.get(n):
                    size = min(k.local_flow_control_window(n), k.max_outbound_frame_size, len(left[n]))
                    if size <= 0: return
                    k.send_data(n, left[n][:size]); left[n] = left[n][size:]
                if n in left: del left[n]; k.end_stream(n)
            while data := c.recv(65536):
                for e in k.receive_data(data):
                    if isinstance(e, h2.events.RequestReceived): heads[e.stream_id], bodies[e.stream_id] = dict(e.headers), b""
                    elif isinstance(e, h2.events.DataReceived): bodies[e.stream_id] += e.data; k.acknowledge_received_data(e.flow_controlled_length, e.stream_id)
                    elif isinstance(e, h2.events.WindowUpdated):
                        for n in [e.stream_id] if e.stream_id else list(left): more(n)
                    elif isinstance(e, h2.events.StreamEnded):
                        n = e.stream_id; seen.append((heads[n], bodies[n]))
                        if act: act(k, n, c)
                        elif heads[n][":path"] == "/none": k.send_headers(n, [(":status", "204")], end_stream=True)
                        else: k.send_headers(n, [(":status", "200"), ("x-a", "b")]); left[n] = BIG if heads[n][":path"] == "/big" else b"over two"; more(n)
                c.sendall(k.data_to_send())
        def quiet(c):
            try: one(c)
            except (OSError, Exception): pass
            c.close()
        def serve():
            while True:
                try: c, _ = l.accept()
                except OSError: return
                threading.Thread(target=quiet, args=(c,), daemon=True).start()
        threading.Thread(target=serve, daemon=True).start()
        return l.getsockname()[1], seen

    def test_http_two(self):
        port, seen = self.two("ec")
        code, out, err = self.get(port, "--http2", "-i", items=["X-A:1"])
        self.assertEqual((code, out.split(b"  ")[0], b"\nx-a: b\n\nover two" in out), (0, b"HTTP/2 200", True), (out, err))
        self.assertNotIn(b"curlew-", out.lower())
        heads = seen[0][0]
        self.assertEqual((heads[":authority"], heads["x-a"], [h for h in heads if h.startswith("curlew")]), (f"localhost:{port}", "1", []))
        self.assertEqual(self.get(port, "--http2", path="/big")[1], BIG)
        with open(self.f + "/up2", "wb") as f: f.write(BIG)
        code, out, err = self.get(port, "--http2", "-d", f"@{self.f}/up2")
        self.assertEqual((code, seen[-1][0][":method"], seen[-1][1] == BIG), (0, "POST", True), err)
        self.assertEqual(self.get(port, "--http2", path="/none")[:2], (0, b""))
        # Through a proxy, and to a server that has only 1.1
        way, asked = self.proxy()
        self.assertEqual((self.get(port, "--http2", "-x", f"127.0.0.1:{way}")[1], len(asked)), (b"over two", 1))
        self.assertIn(b"over TLSv1.3", self.get(self.server("ec", most="TLSv1_3"), "--http2")[1])

    def test_http_two_without_tls(self):
        port, seen = self.two()
        code, out, err = self.run_it("--http2", f":{port}/a", "k=v")
        self.assertEqual((code, out, seen[0][0][":scheme"], seen[0][1]), (0, b"over two", "http", b'{"k":"v"}'), err)
        code, out, err = self.run_it("--http2", f":{self.plain()}/")
        self.assertEqual((code, out), (1, b"")); self.assertIn("HTTP/2", err)

    def test_http_two_gone_wrong(self):
        def reset(k, n, c): k.reset_stream(n, 7)
        def half(k, n, c): k.send_headers(n, [(":status", "200")]); k.send_data(n, b"half"); c.sendall(k.data_to_send()); k.reset_stream(n, 2)
        def bye(k, n, c): k.close_connection(1, last_stream_id=0)
        def cut(k, n, c): k.send_headers(n, [(":status", "200")]); k.send_data(n, b"half"); c.sendall(k.data_to_send()); c.close()
        dice = random.Random(9)
        def noise(k, n, c): c.sendall(dice.randbytes(300))
        for act, words in ((reset, "stopped the request (code 7)"), (half, "stopped in the middle"), (bye, "doesn't take the request"), (cut, ""), *[(noise, "HTTP/2")] * 6):
            with self.subTest(act.__name__):
                code, out, err = self.run_it("--http2", "-t", "3", f":{self.two(act=act)[0]}/")
                self.assertNotEqual(code, 0); self.assertTrue(err.startswith("curlew: "), err); self.assertNotIn("panic", err)
                if act is not noise: self.assertIn(words, err)

    # ------------------------------------------------------------ WebSocket

    def socket(self, cert=None, answer=None, most="TLSv1_3"):
        """A WebSocket server; `answer` is what it says to the handshake instead."""
        l, seen, heads = socket.create_server(("127.0.0.1", 0)), [], []
        self.addCleanup(l.close)
        context = None
        if cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(f"{self.f}/{cert}.pem", f"{self.f}/{cert}.key"); context.maximum_version = getattr(ssl.TLSVersion, most)
        def one(c):
            if context: c = context.wrap_socket(c, server_side=True)
            c.settimeout(9)
            f = c.makefile("rb")
            head = b""
            while not head.endswith(b"\r\n\r\n"):
                more = f.readline()
                if not more: return
                head += more
            heads.append(head.decode())
            if answer is not None: c.sendall(answer); return c.close()
            key = [line.split(": ")[1] for line in heads[-1].split("\r\n") if line.startswith("Sec-WebSocket-Key: ")][0]
            c.sendall(b"HTTP/1.1 101 Go\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nX-A: b\r\nSec-WebSocket-Accept: " + sockets.accept(key).encode() + b"\r\n\r\n")
            def read(n):
                data = f.read(n)
                if len(data) < n: raise OSError
                return data
            sockets.talk(read, c.sendall, seen)
            f.close(); c.close()
        def quiet(c):
            try: one(c)
            except OSError: pass
        def serve():
            while True:
                try: c, _ = l.accept()
                except OSError: return
                threading.Thread(target=quiet, args=(c,), daemon=True).start()
        threading.Thread(target=serve, daemon=True).start()
        return l.getsockname()[1], seen, heads

    def chat(self, url, said, *args, ca=None):
        run = [*RUN, f"{self.f}/{ca}"] if ca else []
        r = subprocess.run([*run, PROGRAM, *args, url], input=said, capture_output=True, timeout=20, env={**os.environ, "CURLEW_HOME": self.f})
        self.assertNotIn(b"panic", r.stderr)
        return r.returncode, r.stdout, r.stderr.decode()

    def test_web_socket(self):
        port, seen, heads = self.socket()
        code, out, err = self.chat(f"ws://localhost:{port}/a?b", b"one\ntwo \xc4\x9f\n\nsplit\nping\nlast", "-d", "first")
        self.assertEqual((code, out.decode(), err), (0, "hello\nfirst\none\ntwo ğ\nin two parts\nlast\nlast words\n", ""))
        self.assertEqual([d for k, d in seen if k == 1], [b"first", b"one", "two ğ".encode(), b"split", b"ping", b"last"])
        self.assertIn((10, b"are you there"), seen); self.assertEqual(seen[-1], (8, b"\x03\xe8"))
        self.assertTrue(heads[0].startswith(f"GET /a?b HTTP/1.1\r\nHost: localhost:{port}\r\n"), heads[0]); self.assertNotIn("curlew-", heads[0].lower())
        self.assertEqual(self.chat(f"ws://localhost:{port}", b"binary\nbig\n")[1], b"hello\n" + bytes(range(8)) + b"\n" + b"x" * 3_000_000 + b"\nlast words\n")
        many = [b"%d " % i + b"z" * 9000 for i in range(1500)]
        self.assertEqual(self.chat(f"ws://localhost:{port}", b"\n".join(many))[1].split(b"\n")[1:-2], many)
        code, out, err = self.chat(f"ws://localhost:{port}", b"bye\nnever\n", "-i")
        self.assertEqual((code, out.split(b"  ")[0], b"\nX-A: b\n" in out and out.endswith(b"\n\nhello\n"), err), (0, b"HTTP 101", True, "curlew: Closed: 4000 enough\n"), out)

    def test_web_socket_over_tls_and_proxies(self):
        for most in ("TLSv1_2", "TLSv1_3"):
            port, seen, _ = self.socket("ec", most=most)
            with self.subTest(most): self.assertEqual(self.chat(f"wss://localhost:{port}/", b"hi\n", ca="ca.pem")[:2], (0, b"hello\nhi\nlast words\n"))
        self.assertIn("doesn't know who signed", self.chat(f"wss://localhost:{port}/", b"", ca="self.pem")[2])
        self.assertEqual(self.chat(f"wss://localhost:{port}/", b"hi\n", "-k", ca="self.pem")[0], 0)
        for kind in ("http", "socks5"):
            way, asked = self.proxy(kind)
            with self.subTest(kind): self.assertEqual((self.chat(f"ws://a.test:{self.socket()[0]}/", b"hi\n", "-x", f"{kind}://127.0.0.1:{way}")[1], len(asked)), (b"hello\nhi\nlast words\n", 1))

    def test_web_socket_gone_wrong(self):
        for said, words, code in ((b"cut", "hung up", 1), (b"noise", "broke a rule", 1), (b"bad", "isn't UTF-8", 1)):
            with self.subTest(said):
                got, out, err = self.chat(f"ws://localhost:{self.socket()[0]}/", said + b"\n")
                self.assertEqual((got, out), (code, b"hello\n"), err); self.assertIn(words, err)
        for answer, words in ((b"HTTP/1.1 401 No\r\n\r\n", "It answered 401"), (b"", "hung up"), (b"what\r\n\r\n", "isn't HTTP"), (b"HTTP/1.1 101 Go\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: AAAAAAAAAAAAAAAAAAAAAAAAAAA=\r\n\r\n", "key is wrong"), (b"x" * 99999, "too long")):
            with self.subTest(answer[:20]):
                got, out, err = self.chat(f"ws://localhost:{self.socket(answer=answer)[0]}/", b"")
                self.assertEqual((got, out), (1, b"")); self.assertIn(words, err)

    # ------------------------------------------------------------ the same care on every way to a server

    def ways(self):
        """Options that make it use connections of its own, also for TLS 1.3."""
        way, _ = self.proxy()
        return ["--http2"], ["-x", f"127.0.0.1:{way}"], ["-x", f"127.0.0.1:{way}", "--http2"]

    def test_certificates_on_every_way(self):
        for args in self.ways():
            for cert, words in (("other", "for another name"), ("old", "out of date"), ("self", "doesn't know who signed")):
                for most in ("TLSv1_2", "TLSv1_3"):
                    with self.subTest(args=args[-1], cert=cert, most=most):
                        Handler.seen.clear()
                        self.refused(self.server(cert, most=most), words, *args)
                        self.assertEqual(Handler.seen, [])
        for cert, words in (("other", "for another name"), ("old", "out of date"), ("self", "doesn't know who signed")):
            with self.subTest("wss", cert=cert):
                port, seen, heads = self.socket(cert)
                code, out, err = self.chat(f"wss://localhost:{port}/", b"secret\n", ca="ca.pem")
                self.assertEqual((code, out, heads), (1, b"", [])); self.assertIn(words, err)

    def test_nobody_can_make_it_use_less_on_every_way(self):
        def lie(n, back, data): return (b"\x15\x03\x03\x00\x02\x02\x46" if back else data) if n == 0 else data
        for args in self.ways():
            with self.subTest(args=args[-1]): self.refused(self.between(self.server("ec", most="TLSv1_3"), lie), "keeps it from being used", *args)

    def test_no_changed_byte_gets_through_the_newest_tls(self):
        port, dice = self.server("ec", most="TLSv1_3"), random.Random(11)
        def one(i, args):
            at, bit, passed, turned = dice.randrange(1, 3000), 1 << dice.randrange(8), [0], [False]
            def flip(n, back, data):
                if n or not back: return data
                p, passed[0] = passed[0], passed[0] + len(data)
                if p <= at < p + len(data): data = bytearray(data); data[at - p] ^= bit; turned[0] = True
                return bytes(data)
            code, out, err = self.get(self.between(port, flip), *args, path="/big", seconds="3")
            return at, turned[0], code, BIG.startswith(out), err
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for at, turned, code, whole, err in pool.map(lambda i: one(i, [["--http2"], []][i % 2]), range(32)):
                with self.subTest(at=at): self.assertTrue(turned); self.assertNotEqual(code, 0, "a changed byte was taken"); self.assertTrue(whole); self.assertNotIn("panic", err)

    def test_a_password_for_the_proxy_stays_there(self):
        way, seen = self.proxy(login=b"ada:pw")
        Handler.seen.clear()
        self.assertEqual(self.get(self.server("ec"), "-x", f"http://ada:pw@127.0.0.1:{way}")[0], 0)
        self.assertIn(b"Proxy-Authorization: Basic ", seen[0])
        self.assertFalse([h for h in Handler.seen[-1][3] if h.lower().startswith("proxy")])


if __name__ == "__main__": unittest.main(warnings="ignore")
