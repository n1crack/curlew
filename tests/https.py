#!/usr/bin/env python3
"""HTTPS against servers of every kind, honest ones and others.

    python3 tests/https.py ./curlew

It makes its own certificates with openssl, and puts its own authority in the place of this machine's list for the
program only, in a mount namespace. Without openssl or unshare it's skipped. Nothing outside the temporary folder changes.
"""
import http.server, os, random, socket, ssl, subprocess, sys, tempfile, threading, time, unittest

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


if __name__ == "__main__": unittest.main(warnings="ignore")
