#!/usr/bin/env python3
"""Runs the real program against a server on this machine.

    python3 tests/e2e.py ./curlew [Commands|Window]

Covers what the unit tests can't: sockets, pipes, a terminal, exit codes and the MCP session.
"""
import base64, hashlib, pathlib, gzip, http.server, json, os, random, shutil, signal, socket, struct, subprocess, sys, tempfile, threading, time, unittest, urllib.parse, xml.etree.ElementTree

try: import pty
except ImportError: pty = None  # Windows; tests/win.py looks at the window there

import sockets
from screen import Screen

CODES, ASKED = {}, []
PROGRAM = os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else os.path.abspath("curlew")
BIG = bytes(range(256)) * 4096 * 20  # 20 MB


class Handler(http.server.BaseHTTPRequestHandler):
    paths = []

    def log_message(self, *_): pass

    def reply(self, status, body=b"", **headers):
        self.send_response(status)
        for name, value in headers.items(): self.send_header(name.replace("_", "-"), value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "HEAD": return
        try: self.wfile.write(body)
        except ConnectionError: self.close_connection = True  # One test hangs up on purpose

    def give(self, status, body):
        self.send_response(status); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def answer(self):
        sent = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Handler.paths.append(self.path)
        path = self.path.split("?")[0].replace("http://a.test", "")
        if path == "/ws":
            self.wfile.write(b"HTTP/1.1 101 Go\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + sockets.accept(self.headers["Sec-WebSocket-Key"]).encode() + b"\r\n\r\n")
            def read(n):
                data = self.rfile.read(n)
                if len(data) < n: raise ConnectionError
                return data
            self.close_connection = True
            Handler.said = []
            try: return sockets.talk(read, self.wfile.write, Handler.said)
            except ConnectionError: return
            finally: Handler.left = time.time()
        if path == "/login":
            Handler.logins = getattr(Handler, "logins", 0) + 1
            return self.reply(200, json.dumps({"data": {"token": f"t{Handler.logins}", "user": json.loads(sent)["user"]}}).encode(), Content_Type="application/json")
        if path == "/id/.well-known/openid-configuration":
            at = f"http://{self.headers['Host']}/id"
            return self.give(200, json.dumps({"authorization_endpoint": at + "/authorize", "token_endpoint": at + "/token", "device_authorization_endpoint": at + "/device"}).encode())
        if path == "/id/authorize":  # a person who always says yes
            q = dict(urllib.parse.parse_qsl(self.path.split("?")[1]))
            CODES["c1"] = q["code_challenge"]
            self.send_response(302); self.send_header("Location", f"{q['redirect_uri']}?code=c1&state={q['state']}"); self.send_header("Content-Length", "0"); self.end_headers(); return
        if path in ("/id/token", "/id/device"):
            q = dict(urllib.parse.parse_qsl(sent.decode()))
            ASKED.append(q.get("grant_type", "device"))
            if path == "/id/device": return self.give(200, json.dumps({"device_code": "d", "user_code": "AB-12", "verification_uri": f"http://{self.headers['Host']}/page", "interval": 1}).encode())
            if q["grant_type"] == "authorization_code" and (q["code"] != "c1" or base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).rstrip(b"=").decode() != CODES["c1"]):
                return self.give(400, b'{"error":"invalid_grant"}')
            if q["grant_type"].endswith("device_code") and ASKED.count(q["grant_type"]) == 1: return self.give(400, b'{"error":"authorization_pending"}')
            # The secret has to come in the header here
            if q["grant_type"] == "client_credentials" and self.headers.get("Authorization") != "Basic " + base64.b64encode(b"me:s%2B1").decode(): return self.give(401, b'{"error":"invalid_client"}')
            return self.give(200, json.dumps({"access_token": f"t{len(ASKED)}", "refresh_token": "r", "expires_in": 31 if len(ASKED) == 1 else 3600}).encode())
        if path == "/cookies":  # sets what the query says and goes on to /echo
            self.send_response(302); self.send_header("Location", "/echo")
            for one in self.path.split("?")[1].split("&"): self.send_header("Set-Cookie", one.replace("%20", " "))
            self.send_header("Content-Length", "0"); self.end_headers(); return
        if path == "/page": return self.reply(200, b"<title>T</title><nav>no</nav><main><h1>Hi</h1><p>One <b>two</b> <a href=/b>three</a></main>", Content_Type="text/html")
        if path == "/graphql":
            asked = json.loads(sent)
            text = {"data": {"__schema": {"queryType": {"name": "Query"}, "types": [{"kind": "OBJECT", "name": "Query", "fields": [{"name": "me", "args": [], "type": {"kind": "SCALAR", "name": "ID"}}]}]}}} if "__schema" in asked["query"] else {"data": asked}
            return self.reply(200, json.dumps(text).encode(), Content_Type="application/json")
        if path == "/raw": return self.reply(200, self.headers.get("Content-Type", "").encode() + b"\n" + sent)
        if path == "/big": return self.reply(200, BIG)
        if path == "/slow": time.sleep(3)
        if path == "/gzip": return self.reply(200, gzip.compress(b"unpacked"), Content_Encoding="gzip")
        if path == "/moved": return self.reply(302, Location="/echo")
        if path == "/round": return self.reply(302, Location="/round")
        if path.startswith("/status/"): return self.reply(int(path[8:]), b"oops")
        if path == "/long": return self.reply(200, b"first\n" + b"word " * 400 + b"\nlast\n" + b"x\n" * 200, Content_Type="text/plain")
        if path == "/escape": return self.reply(200, b"a\x1b[2Jb", Content_Type="text/plain")
        if path == "/events":  # one at once, the next a second later, then more of them for as long as somebody listens
            self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
            self.close_connection = True
            try:
                for i in range(3 if "short" in self.path else 1000):
                    self.wfile.write(b"data: event-%d\n\n" % i); self.wfile.flush(); time.sleep(0.5)
            except ConnectionError: Handler.left = time.time()
            return
        if path == "/chunked":
            self.send_response(200); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
            for part in (b"one ", b"two"): self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
            return self.wfile.write(b"0\r\n\r\n")
        told = {"method": self.command, "path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": sent.decode()}
        self.reply(200, json.dumps(told).encode(), Content_Type="application/json")

    protocol_version = "HTTP/1.1"
    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_PURGE = do_LINK = answer


class Base(unittest.TestCase):
    def wait_for(self, check, what, tries=300):
        for _ in range(tries):
            try:
                got = check()
                if got: return got
            except (OSError, ValueError, IndexError): pass
            time.sleep(0.01)
        self.fail(f"Never happened: {what}")

    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.server.daemon_threads = True
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.at = f":{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        self.env = {**os.environ, "CURLEW_HOME": self.home}
        # Most tests write a request as text; without this the window makes it in parts
        with open(self.home + "/window", "w") as f: f.write("view = text\n")

    def run_it(self, *args, code=0, stdin=b""):
        done = subprocess.run([PROGRAM, *args], input=stdin, capture_output=True, env=self.env, timeout=30)
        self.assertEqual(done.returncode, code, done.stderr.decode())
        return done

    def echo(self, *args, **more): return json.loads(self.run_it(*args, **more).stdout)

    def in_terminal(self, *args):
        if not pty: self.skipTest("needs a Unix terminal")
        main, side = pty.openpty()
        child = subprocess.Popen([PROGRAM, *args], stdin=side, stdout=side, stderr=side, env=self.env)
        os.close(side)
        out = b""
        while True:
            try: part = os.read(main, 65536)
            except OSError: break  # Linux reports the closed terminal as an error
            if not part: break
            out += part
        os.close(main)
        self.assertEqual(child.wait(30), 0)
        return out


class Commands(Base):
    def test_collections_come_in_and_go_out(self):
        self.run_it("import", "users/add", "curl https://x.dev/users -d a=1")
        done = self.run_it("export", "users")
        with open(self.home + "/c.json", "wb") as f: f.write(done.stdout)
        self.assertEqual(json.loads(done.stdout)["item"][0]["request"]["method"], "POST")
        self.assertIn(b"1 request in users 2", self.run_it("import", self.home + "/c.json").stderr)
        self.assertEqual(self.run_it("show", "users 2/add").stdout, self.run_it("show", "users/add").stdout)
        self.run_it("import", self.home + "/none.json", code=1)

    def test_a_folder_is_sent_at_once(self):
        for i in range(30): self.run_it("import", f"all/{i:02}", f"curl http://127.0.0.1{self.at}/echo?{i}")
        started = time.time()
        out = self.run_it("run", "all").stdout.decode()
        self.assertTrue(out.startswith("." * 30 + " " * 20 + "  100%\n30 of 30 good in "), out)
        self.assertLess(time.time() - started, 3)
        self.run_it("import", "all/gone", f"curl http://127.0.0.1{self.at}/status/404")
        self.run_it("import", "all/slow", f"curl http://127.0.0.1{self.at}/slow")
        started = time.time()
        out = self.run_it("run", "all/", code=1).stdout.decode()
        self.assertIn("X   all/gone  GET  404", out)
        self.assertTrue(out.split("\n")[0][:-6].rstrip().endswith("."), "the slow one comes last")
        with open(self.home + "/requests/all/gone.req", "a") as f: f.write("# Expect-Status: 404\n")
        self.assertIn("32 of 32 good", self.run_it("run", "/").stdout.decode())
        self.run_it("run", "none/", code=1)

    def test_answers_are_checked(self):
        def put(name, text):
            os.makedirs(os.path.dirname(f"{self.home}/requests/{name}"), exist_ok=True)
            with open(f"{self.home}/requests/{name}.req", "w") as f: f.write(text)
        put("t/good", f"POST {self.at}/echo\n# Expect-Status: 200\n# Expect-Header: content-type contains json\n# Expect-Body: method == POST\n# Expect-Body: body contains {{{{who}}}}\n\nhi Ada\n")
        put("t/bad", f"GET {self.at}/echo\n# Expect-Status: 201\n# Expect-Body: headers.accept == x\n")
        put("gone", f"GET {self.at}/status/404\n# Expect-Status: 404\n")
        self.assertIn(b"1 of 1 good", self.run_it("test", "t/good", "--var", "who=Ada").stdout)
        self.assertIn(b"ok  gone  GET  404", self.run_it("test", "gone").stdout)
        out = self.run_it("test", "--var", "who=Ada", "--junit", self.home + "/report.xml", code=1).stdout.decode()
        self.assertIn("X   t/bad  GET  200", out)
        self.assertIn("      status 201: got 200\n      body headers.accept == x: got */*\nok  t/good", out)
        suite = xml.etree.ElementTree.parse(self.home + "/report.xml").getroot()[0]
        self.assertEqual((suite.get("tests"), suite.get("failures")), ("3", "1"))
        self.assertEqual([c.get("name") for c in suite if len(c)], ["bad"])
        self.run_it("test", "none", code=1)

    def test_json_can_have_comments(self):
        body = '{\n  // who\n  "a": "http://x//y", // {{gone}}\n  /* "b": 1, */\n  "c": 2,\n  // "d": 3\n}'
        os.makedirs(self.home + "/requests")
        with open(self.home + "/requests/noted.req", "w") as f: f.write(f"POST 127.0.0.1{self.at}/echo\n\n{body}\n")
        got = json.loads(self.run_it("run", "noted").stdout)
        self.assertEqual(json.loads(got["body"]), {"a": "http://x//y", "c": 2})
        self.assertNotIn("who", got["body"])
        self.assertIn("// who", self.run_it("show", "noted").stdout.decode())

    def test_checks_do_not_wait_for_each_other(self):
        os.makedirs(self.home + "/requests/many")
        for i in range(60):
            with open(f"{self.home}/requests/many/{i}.req", "w") as f: f.write(f"GET 127.0.0.1{self.at}/echo?{i}\n# After: const r = response.json()\n# After: return r.path === '/echo?{i if i != 7 else 'no'}'\n")
        out = self.run_it("test", "many", code=1).stdout.decode()
        self.assertIn("59 of 60 good", out)
        self.assertIn("the script returned false", out)

    def test_a_value_is_there_for_all_that_come_later(self):
        os.makedirs(self.home + "/requests/story")
        put = lambda name, text: pathlib.Path(f"{self.home}/requests/story/{name}.req").write_text(text)
        put("00", f"GET 127.0.0.1{self.at}/echo\n# After: env.first = 'one'\n")
        for i in range(1, 40): put(f"{i:02}", f"GET 127.0.0.1{self.at}/echo?{{{{first}}}}\n# After: return response.json().path === '/echo?' + env.first\n")
        put("50", f"GET 127.0.0.1{self.at}/echo\n# After: env.first = 'two'\n")
        put("51", f"GET 127.0.0.1{self.at}/echo?{{{{first}}}}\n# After: return response.json().path === '/echo?two'\n")
        self.assertIn("42 of 42 good", self.run_it("test", "story").stdout.decode())

    def test_what_changes_something_goes_alone(self):
        now, most, seen = [0, 0], [0, 0], []
        lock = threading.Lock()
        class Place(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                k = self.command == "POST"
                with lock:
                    now[k] += 1; most[k] = max(most[k], now[k]); seen.append(self.path)
                    busy = self.path.startswith("/few") and now[0] > 2
                    mixed = k and now[0]
                time.sleep(0.02)
                with lock: now[k] -= 1
                self.send_response(429 if busy else 500 if mixed else 200); self.send_header("Content-Length", "0"); self.end_headers()
            do_POST = do_GET
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Place); server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        for folder, count in ("story", 30), ("few", 20):
            os.makedirs(f"{self.home}/requests/{folder}")
            for i in range(count): pathlib.Path(f"{self.home}/requests/{folder}/{i:02}.req").write_text(f"{'POST' if folder == 'story' and i % 10 == 9 else 'GET'} 127.0.0.1:{server.server_port}/{folder}/{i:02}\n")
        self.assertIn("30 of 30 good", self.run_it("test", "story").stdout.decode())
        self.assertEqual(most[1], 1)
        self.assertGreater(most[0], 1)
        for i in 9, 19, 29: self.assertEqual(seen[i], f"/story/{i:02}")
        # Too many at once for this one; each of them is fine alone
        self.assertIn("20 of 20 good", self.run_it("test", "few").stdout.decode())
        # A way to set a variable that can't be seen in the script
        os.makedirs(self.home + "/requests/hidden")
        pathlib.Path(self.home + "/requests/hidden/a.req").write_text(f"GET 127.0.0.1{self.at}/echo\n# After: this['en' + 'v'].sly = 1\n")
        done = subprocess.run([PROGRAM, "test", "hidden"], env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 1)
        self.assertIn("sets sly in a way", done.stdout)

    def test_the_last_in_the_list_has_the_last_word(self):
        os.makedirs(self.home + "/requests/words")
        for i in range(60): pathlib.Path(f"{self.home}/requests/words/{i:02}.req").write_text(f"GET 127.0.0.1{self.at}/echo\n# After: env.word = '{i}'\n# After: env.own{i} = 'x'\n")
        pathlib.Path(f"{self.home}/requests/words/99.req").write_text(f"GET 127.0.0.1{self.at}/echo?{{{{word}}}}{{{{own0}}}}{{{{own59}}}}\n# After: return response.json().path === '/echo?59xx'\n")
        for _ in range(5): self.assertIn("61 of 61 good", self.run_it("test", "words").stdout.decode())

    def test_scripts_link_requests(self):
        def put(name, text):
            os.makedirs(os.path.dirname(f"{self.home}/requests/{name}"), exist_ok=True)
            with open(f"{self.home}/requests/{name}.req", "w") as f: f.write(text)
        put("auth/log in", f'POST {self.at}/login\n# After: env.token = response.json().data.token\n\n{{"user": "ada"}}\n')
        put("me", f'GET {self.at}/echo\nAuthorization: Bearer {{{{token}}}}\n# Before: if (expired(env.token)) {{\n# Before:   await run("auth/log in")\n# Before: }}\n# Before: request.headers.set("X-Sign", hmac(env.token, "a"))\n# After: const got = response.json()\n# After: test("is signed", () => expect(got.headers["x-sign"]).to.equal(hmac(env.token, "a")))\n# After: console.log("hello", got.method)\n')
        first = self.run_it("run", "me")
        token = json.loads(first.stdout)["headers"]["authorization"]
        self.assertRegex(token, "Bearer t[0-9]+")
        self.assertEqual(first.stderr, b"hello GET\n")
        # The token is there from now on, and only this user can read it
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], token)
        self.assertEqual(os.stat(self.home + "/values.env").st_mode & 0o77 if os.name != "nt" else 0, 0)
        # With an environment it goes into that one's secret file
        os.makedirs(self.home + "/env"); open(self.home + "/env/dev.env", "w").close()
        self.assertNotEqual(self.echo("run", "me", "-e", "dev")["headers"]["authorization"], token)
        with open(self.home + "/env/dev.secret.env") as f: self.assertIn("token = t", f.read())
        # In a folder they go one after the other, in the order of the list
        put("f/b", f"GET {self.at}/echo?made\n# After: env.made = response.json().path\n")
        put("f/a", f"GET {self.at}/echo?a\n# After: test(\"made\", () => env.made.includes(\"made\"))\n")
        with open(self.home + "/order", "w") as f: f.write("f/b\nf/a\n")
        self.assertIn(b"2 of 2 good", self.run_it("run", "f/").stdout)
        self.assertIn(b"the script stopped, line 1: x would be undefined", self.run_it(*self.with_line(put, "env.x = response.json().none"), code=1).stderr)
        self.assertIn(b"Not as expected: is made", self.run_it(*self.with_line(put, 'test("is made", () => response.status === 201)'), code=1).stderr)
        self.assertIn(b"ran for 5 seconds", self.run_it(*self.with_line(put, "while (true) {}"), code=1).stderr)
        self.assertIn(b"memory", self.run_it(*self.with_line(put, "let a = []; while (true) a.push(new Array(1e6).fill(1))"), code=1).stderr)
        self.run_it(*self.with_line(put, "const f = () => f(); f()"), code=1)

    def oauth(self, way, more=""):
        with open(self.home + "/requests/me.req", "w") as f: f.write(f"GET http://127.0.0.1{self.at}/echo\n# OAuth: {way}\n# OAuth-Server: http://127.0.0.1{self.at}/id\n# OAuth-Client: me\n# OAuth-Scope: a b\n{more}")

    @unittest.skipIf(os.name == "nt", "the browser here is a shell script")
    def test_oauth_signs_in_and_renews(self):
        os.makedirs(self.home + "/requests", exist_ok=True)
        ASKED.clear()
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0)); port = free.getsockname()[1]
        self.oauth("browser", f"# OAuth-Callback: http://127.0.0.1:{port}/cb\n")
        self.assertIn(b"Sign in first", self.run_it("run", "me", code=1).stderr)
        # A browser that follows the redirect, after a stranger tried
        browser = self.home + "/browser"
        with open(browser, "w") as f: f.write(f"#!/bin/sh\n(curl -s 'http://127.0.0.1:{port}/cb?code=x&state=y'; curl -sL \"$1\" > {self.home}/said) >/dev/null 2>&1 &\n")
        os.chmod(browser, 0o755)
        done = subprocess.run([PROGRAM, "login", "me"], env={**os.environ, "CURLEW_HOME": self.home, "BROWSER": browser}, capture_output=True, timeout=20)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.wait_for(lambda: "You are signed in" in pathlib.Path(self.home, "said").read_text(), "the page in the browser")
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], "Bearer t1")
        if os.name != "nt": self.assertEqual(os.stat(self.home + "/tokens").st_mode & 0o77, 0)
        time.sleep(1.5)  # less than half a minute is left, so it's renewed
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], "Bearer t2")
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], "Bearer t2")
        self.assertEqual(ASKED, ["authorization_code", "refresh_token"])
        self.assertIn(b"Signed out", self.run_it("logout", "me").stderr)
        self.run_it("run", "me", code=1)
        # Without a person
        self.oauth("client", "# OAuth-Secret: s+1\n")
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], "Bearer t4")
        # On another device
        self.oauth("device")
        done = subprocess.run([PROGRAM, "login", "me"], env={**os.environ, "CURLEW_HOME": self.home, "BROWSER": "true"}, capture_output=True, timeout=20)
        self.assertIn(b"Enter the code AB-12", done.stderr)
        self.assertEqual(self.echo("run", "me")["headers"]["authorization"], "Bearer t7")

    def test_cookies_are_kept_and_sent(self):
        self.assertEqual(self.echo(f"{self.at}/cookies?sid=s3cret;%20Path=/&b=2;%20Max-Age=100", "-L")["headers"]["cookie"], "sid=s3cret; b=2")
        self.assertEqual(self.echo(f"{self.at}/echo")["headers"]["cookie"], "sid=s3cret; b=2")
        self.assertEqual(self.echo(f"{self.at}/echo", "Cookie:sid=own")["headers"]["cookie"], "sid=own; b=2")
        self.assertNotIn("cookie", self.echo(f"{self.at}/echo", "--no-cookies")["headers"])
        self.assertNotIn("cookie", self.echo(f"127.0.0.1{self.at}/echo")["headers"])
        if os.name != "nt": self.assertEqual(os.stat(self.home + "/cookies").st_mode & 0o77, 0)
        out = self.run_it("cookies").stdout.decode()
        self.assertIn("localhost/  sid  until cleared", out)
        self.assertNotIn("s3cret", out)
        # A request can do without, and a folder keeps what comes
        self.run_it("import", "f/a", f"curl 'http://127.0.0.1{self.at}/cookies?c=3'")
        self.run_it("import", "f/b", f"curl http://127.0.0.1{self.at}/echo")
        with open(self.home + "/requests/f/b.req", "a") as f: f.write("# Cookies: off\n")
        self.run_it("run", "f/")
        self.assertNotIn("cookie", self.echo("run", "f/b")["headers"])
        self.assertIn(b"  c  ", self.run_it("cookies", "127.0").stdout)
        self.assertIn(b"3 cookies forgotten", self.run_it("cookies", "--clear").stderr)
        self.assertEqual(self.run_it("cookies").stdout, b"No cookies\n")

    def test_data_comes_out_of_json_and_code_runs(self):
        self.assertEqual(self.run_it(f"{self.at}/echo?a=1", "X-A:7", "--pick", "headers>x-a").stdout, b"7\n")
        self.assertEqual(self.run_it("GET", f"{self.at}/echo", "--pick", "headers>(host+accept)").stdout.decode(), f"localhost{self.at}\t*/*\n")
        self.run_it(f"{self.at}/echo", "--pick", "nope", code=1)
        # The code does what the request does
        for language, program in (("js", ["node", "--input-type=module"]), ("php", ["php"])):
            text = self.run_it("PUT", f"127.0.0.1{self.at}/echo?q=$x", "X-A:it's $1", "n=ş'\"", "--code", language).stdout
            if not shutil.which(program[0]): continue
            # A Windows PHP inside WSL doesn't always reach this server
            if language == "php" and (subprocess.run(["php", "-r", "echo PHP_OS_FAMILY;"], capture_output=True).stdout == b"Windows") != (os.name == "nt"): continue
            out = subprocess.run(program, input=text, capture_output=True, timeout=20).stdout.decode()
            got = json.loads(out[out.index("{"):])
            self.assertEqual((got["method"], got["path"], got["headers"]["x-a"], json.loads(got["body"])), ("PUT", "/echo?q=$x", "it's $1", {"n": "ş'\""}), language)
        self.assertIn(b"requests.request(", self.run_it("x.dev", "--code", "python").stdout)
        self.assertIn(b"http.NewRequest(", self.run_it("x.dev", "--code", "go").stdout)
        self.run_it("x.dev", "--code", "cobol", code=1)

    def test_two_answers_are_compared(self):
        self.run_it("diff", f"{self.at}/echo?a=1", f"{self.at}/echo?a=1")
        done = self.run_it("diff", f"{self.at}/echo?a=1", f"{self.at}/echo?a=2", code=1)
        self.assertIn(b'-   "path": "/echo?a=1"', done.stdout)
        self.assertIn(b'+   "path": "/echo?a=2"', done.stdout)
        # The same request in two environments
        self.run_it("GET", f"{self.at}/echo?at={{{{where}}}}", "--save", "place")
        os.makedirs(self.home + "/env", exist_ok=True)
        for one in ("dev", "prod"):
            with open(f"{self.home}/env/{one}.env", "w") as f: f.write(f"where = {one}\n")
        self.assertIn(b"at=prod", self.run_it("diff", "place@dev", "place@prod", code=1).stdout)

    def test_a_request_is_repeated(self):
        out = self.run_it(f"{self.at}/echo", "--repeat", "40", "--at-once", "4").stdout.decode()
        self.assertRegex(out, r"^40 requests in .*, 4 at once, \d+ a second")
        for word in ("  200         40", "half under", "slowest", "█"): self.assertIn(word, out)
        self.run_it("127.0.0.1:1", "--repeat", "3", code=1)
        self.run_it("x.dev", "--repeat", "0", code=1)

    def with_line(self, put, line):
        put("one", f"GET {self.at}/echo\n# After: {line}\n")
        return ["run", "one"]

    def test_other_files_come_in(self):
        with open(self.home + "/api.yaml", "w") as f: f.write(f"openapi: 3.0.0\ninfo:\n  title: Yam\nservers:\n  - url: http://127.0.0.1{self.at}\npaths:\n  /echo:\n    get:\n      summary: hello\n")
        self.assertIn(b"1 request in Yam", self.run_it("import", self.home + "/api.yaml").stderr)
        self.assertEqual(self.echo("run", "Yam/hello", "-e", "Yam")["path"], "/echo")
        entry = {"_resourceType": "fetch", "request": {"method": "GET", "url": f"http://127.0.0.1{self.at}/echo?h", "headers": [{"name": "Authorization", "value": "Bearer k3y"}]}}
        with open(self.home + "/web.har", "w") as f: json.dump({"log": {"entries": [entry]}}, f)
        self.run_it("import", self.home + "/web.har")
        name = next(n for n in self.run_it("list").stdout.decode().split("\n") if n.startswith("recording/"))
        self.assertNotIn(b"k3y", self.run_it("show", name).stdout)
        self.assertEqual(self.echo("run", name, "-e", "recording")["headers"]["authorization"], "Bearer k3y")

    def test_files_are_sent(self):
        data = bytes(range(256)) * 9000
        with open(self.home + "/a b.png", "wb") as f: f.write(data)
        got = self.run_it(self.at + "/raw", "name=Ada", f"pic@{self.home}/a b.png").stdout
        self.assertIn(b"multipart/form-data; boundary=", got[:80])
        self.assertIn(b'name="pic"; filename="a b.png"\r\nContent-Type: image/png\r\n\r\n' + data + b"\r\n--", got)
        # In a saved request the path starts at the folder of the requests
        self.run_it("PUT", self.at + "/raw", "-d", f"@{self.home}/a b.png", "--save", "up")
        self.assertIn(b"# Body-File: a b.png\n", self.run_it("show", "up").stdout)
        self.assertEqual(self.run_it("run", "up").stdout, b"image/png\n" + data)
        self.assertIn(b"1 of 1 good", self.run_it("test", "up").stdout)
        self.assertIn(b"No such file", self.run_it(self.at + "/raw", "pic@/none", code=1).stderr)
        # An agent can send what is saved, but not choose a file itself
        ask = lambda tool, **args: json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}) + "\n"
        form = {"Content-Type": "Multipart/Form-Data"}
        lines = ask("run_saved", name="up", max_chars=9) + ask("send_request", url=self.at + "/raw", headers={"# Body-File": self.home + "/a b.png"}, method="PUT") \
            + ask("send_request", url=self.at + "/raw", method="POST", body="a=@/etc/passwd", headers=form) + ask("save_request", name="x", url="x.dev", body="a=@/etc/passwd", headers=form)
        replies = [json.loads(l)["result"] for l in self.run_it("mcp", "--write", stdin=lines.encode()).stdout.splitlines()]
        self.assertEqual([r["isError"] for r in replies], [False, True, True, True], replies)

    def test_a_server_with_only_the_new_kind_of_address(self):
        class Six(http.server.ThreadingHTTPServer): address_family = socket.AF_INET6
        try: server = Six(("::1", 0), Handler)
        except OSError: self.skipTest("this machine has no IPv6")
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for host in ("[::1]", "localhost"):
            self.assertEqual(self.echo(f"http://{host}:{server.server_port}/echo")["headers"]["host"], f"{host}:{server.server_port}")

    def test_events_arrive_one_by_one(self):
        for args in ([], ["-i"], ["-L"]):
            child = subprocess.Popen([PROGRAM, self.at + "/events", "-t", "1", *args], stdout=subprocess.PIPE, env=self.env)
            started, got = time.time(), b""
            while b"event-2\n" not in got: got += os.read(child.stdout.fileno(), 4096)  # past the time limit
            self.assertGreater(time.time() - started, 0.9)
            self.assertEqual(got.count(b"HTTP 200"), int(args == ["-i"]))
            child.stdout.close(); child.wait(10)
        self.assertEqual(self.run_it(self.at + "/events?short").stdout, b"data: event-0\n\ndata: event-1\n\ndata: event-2\n\n")
        out = self.in_terminal(self.at + "/events?short")
        self.assertEqual((out.count(b"HTTP 200"), out.count(b"event-1")), (1, 1))
        # Where nobody watches, the time limit ends it, and what came counts
        ask = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "send_request", "arguments": {"url": self.at + "/events"}}})
        reply = json.loads(self.run_it("mcp", "-t", "1", stdin=ask.encode() + b"\n").stdout)["result"]
        self.assertFalse(reply["isError"], reply); self.assertIn("event-1", reply["content"][0]["text"])
        self.assertIn(b"timed out", self.run_it(self.at + "/slow", "-t", "1", code=1).stderr)

    def test_web_socket_in_a_terminal_and_for_agents(self):
        if pty:
            main, side = pty.openpty()
            child = subprocess.Popen([PROGRAM, f"ws://127.0.0.1{self.at}/ws"], stdin=side, stdout=side, stderr=side, env=self.env)
            os.close(side)
            out = b""
            def until(words):
                nonlocal out
                while words not in out: out += os.read(main, 65536)
            until(b"hello\r\n"); self.assertIn(b"Connected. ", out)
            os.write(main, b"one\n"); until(b"one\r\none\r\n")
            os.write(main, b"bye\n"); until(b"Closed: 4000 enough")
            self.assertEqual(child.wait(5), 0)  # though nobody pressed Ctrl D
            os.close(main)
        ask = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "send_request", "arguments": {"url": f"ws://127.0.0.1{self.at}/ws", "body": "hi"}}})
        reply = json.loads(self.run_it("mcp", stdin=ask.encode() + b"\n").stdout)["result"]
        self.assertFalse(reply["isError"], reply); self.assertTrue(reply["content"][0]["text"].endswith("\n→ hi\n← hello\n← hi\n← last words\n"), reply)
        # A saved one works like every other, also with the rest of its folder
        self.run_it(f"ws://127.0.0.1{self.at}/ws", "-d", "{{word}}", "--save", "live/a")
        self.assertEqual(self.run_it("run", "live/a", "--var", "word=saved").stdout, b"hello\nsaved\nlast words\n")
        self.assertIn(b"1 of 1 good", self.run_it("run", "live/", "--var", "word=saved").stdout)

    def test_items_become_json(self):
        got = self.echo(self.at + "/echo", "name=Ada", "age:=36", "q==a b", "X-Team:core")
        self.assertEqual((got["method"], got["path"]), ("POST", "/echo?q=a+b"))
        self.assertEqual(json.loads(got["body"]), {"name": "Ada", "age": 36})
        self.assertEqual(got["headers"]["x-team"], "core")
        self.assertEqual(got["headers"]["content-type"], "application/json")

    def test_every_method(self):
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            self.assertEqual(self.echo(method, self.at + "/echo")["method"], method)
        self.assertEqual(self.run_it("HEAD", self.at + "/echo").stdout, b"")

    def test_methods_of_ones_own(self):
        got = self.echo("PURGE", self.at + "/echo?a", "k=v")
        self.assertEqual((got["method"], got["path"], got["body"]), ("PURGE", "/echo?a", '{"k":"v"}')); self.assertNotIn("curlew-", str(got["headers"]))
        self.assertIn(b"-X LINK", self.run_it("LINK", "x.dev", "--curl").stdout)
        self.assertIn(b"PURGE :", self.run_it("history").stdout)

    def test_graphql(self):
        q = "query($id: ID!) {\n\n  me(id: $id)\n}"
        got = self.echo(self.at + "/graphql", "-g", q, "id:=7", "name=Ada", "X-A:1")["data"]
        self.assertEqual(got, {"query": q, "variables": {"id": 7, "name": "Ada"}})
        with open(self.home + "/q.graphql", "w") as f: f.write("{ me }\n")
        self.run_it(self.at + "/graphql", "-g", f"@{self.home}/q.graphql", "--save", "q")
        self.assertIn(b"Content-Type: application/graphql\n\n{ me }", self.run_it("show", "q").stdout)
        self.assertEqual(self.echo("run", "q")["data"], {"query": "{ me }"})
        for name in (self.at + "/graphql", "q"): self.assertEqual(self.run_it("schema", name).stdout, b"type Query {\n  me: ID\n}\n")
        self.assertIn(b"doesn't show its schema", self.run_it("schema", self.at + "/echo", code=1).stderr)

    def test_a_page_as_markdown_or_links(self):
        self.assertEqual(self.run_it(self.at + "/page", "-m").stdout.decode(), f"# Hi\n\nOne **two** [three](http://localhost{self.at}/b)\n")
        self.assertEqual(self.run_it(self.at + "/page", "--links").stdout.decode(), f"http://localhost{self.at}/b  three\n")
        self.assertEqual(self.run_it(self.at + "/page", "--pick", "main>(h1+a@href)").stdout.decode(), f"Hi\thttp://localhost{self.at}/b\n")
        self.run_it(self.at + "/page", "--pick", "p {{tag}}", "--save", "scrape")
        self.assertEqual(self.run_it("run", "scrape", "--var", "tag=b").stdout, b"two\n")
        self.assertIn(b"Nothing in the answer", self.run_it(self.at + "/page", "--pick", "h5", code=1).stderr)
        self.assertIn(b"Can't read this", self.run_it(self.at + "/page", "--pick", "a>>b", code=1).stderr)

    def test_stdin_body(self):
        self.assertEqual(self.echo(self.at + "/echo", "-d", "@-", stdin="çay".encode())["body"], "çay")

    def test_a_download_that_is_cut_or_stops_fails(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            def answer():
                for stops in (False, True):
                    c, _ = server.accept()
                    with c:
                        c.recv(4096)
                        c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 300000\r\n\r\n" + b"x" * 200000)
                        if stops: c.recv(1)  # until the other side gives up
            threading.Thread(target=answer, daemon=True).start()
            for words in ("the server hung up before the answer was complete", "timed out"):
                got = subprocess.run([PROGRAM, "--timeout", "1", f"http://127.0.0.1:{server.getsockname()[1]}/"], env={**os.environ, "CURLEW_HOME": self.home, "NO_PROXY": "*"}, capture_output=True, text=True, timeout=20)
                self.assertEqual((got.returncode, len(got.stdout)), (1, 200000))
                self.assertIn(words, got.stderr)

    def test_large_and_encoded_bodies_arrive_whole(self):
        self.assertEqual(self.run_it(self.at + "/big").stdout, BIG)
        self.assertEqual(self.run_it(self.at + "/gzip").stdout, b"unpacked")
        self.assertEqual(self.run_it(self.at + "/chunked").stdout, b"one two")

    def test_a_reader_that_leaves_early_is_fine(self):
        child = subprocess.Popen([PROGRAM, self.at + "/big"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        child.stdout.read(10)
        child.stdout.close()
        errors = child.stderr.read()
        child.stderr.close()
        self.assertIn(child.wait(30), (0, -getattr(signal, "SIGPIPE", 0)))
        self.assertEqual(errors, b"")

    def test_redirects_only_with_follow(self):
        self.assertTrue(self.run_it("-i", self.at + "/moved").stdout.startswith(b"HTTP 302"))
        self.assertEqual(self.echo("-L", self.at + "/moved")["path"], "/echo")
        self.assertIn(b"302 http://localhost", self.in_terminal("-L", self.at + "/moved"))
        self.assertIn(b"Too many redirects", self.run_it("-L", self.at + "/round", code=1).stderr)

    def test_exit_codes(self):
        self.run_it(self.at + "/status/404")
        self.run_it("--fail", self.at + "/status/404", code=4)
        self.run_it("--fail", self.at + "/status/503", code=5)
        self.assertIn(b"refused", self.run_it(":1/x", code=1).stderr)
        self.assertIn(b"Unknown option", self.run_it("--nope", code=1).stderr)

    def test_terminal_output(self):
        shown = self.in_terminal(self.at + "/echo")
        self.assertIn(b"HTTP 200", shown)
        self.assertIn(b'\x1b[36m"method"', shown)
        self.assertNotIn(b"\x1b[2J", self.in_terminal(self.at + "/escape"))

    def test_saved_request_with_a_secret(self):
        os.makedirs(self.home + "/env")
        with open(self.home + "/env/dev.env", "w") as f: f.write(f"host=http://127.0.0.1{self.at}\ntoken=shared\n")
        with open(self.home + "/env/dev.secret.env", "w") as f: f.write("token=s3cret\n")
        self.run_it("{{host}}/echo?key={{token}}", "Authorization:Bearer {{token}}", "--save", "me")
        self.assertEqual(self.echo("run", "me", "-e", "dev")["headers"]["authorization"], "Bearer s3cret")
        for command in (["list"], ["show", "me"], ["history"]):
            out = self.run_it(*command).stdout
            self.assertTrue(out)
            self.assertNotIn(b"s3cret", out)
        with open(self.home + "/history.jsonl") as f: self.assertNotIn("s3cret", f.read())

    def test_curl_there_and_back(self):
        self.run_it("import", "x", f"curl -sSL -X PUT 'http://127.0.0.1{self.at}/echo' -H 'X-A: 1' --data-raw '{{\"a\":1}}'")
        got = self.echo("run", "x")
        self.assertEqual((got["method"], got["headers"]["x-a"], got["body"]), ("PUT", "1", '{"a":1}'))
        self.assertIn(b"curl -X PUT", self.run_it("run", "x", "--curl").stdout)

    def test_mcp_session(self):
        calls = [
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "tools/call", "params": {"name": "send_request", "arguments": {"url": self.at + "/echo"}}},
        ]
        sent = "".join(json.dumps({"jsonrpc": "2.0", **c}) + "\n" for c in calls)
        replies = [json.loads(line) for line in self.run_it("mcp", stdin=sent.encode()).stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3])
        tools = {t["name"]: t for t in replies[1]["result"]["tools"]}
        self.assertNotIn("save_request", tools)
        self.assertEqual(tools["send_request"]["inputSchema"]["required"], ["url"])
        self.assertIn("HTTP 200", replies[2]["result"]["content"][0]["text"])


class Window(Base):
    def window(self, *args, env=None, **more):
        s = Screen(PROGRAM, *args, env={"CURLEW_HOME": self.home, "HOME": self.home, **(env or {})}, **more)
        self.addCleanup(s.close)
        s.settle()
        return s

    def saved(self, name):
        with open(f"{self.home}/requests/{name}.req") as f: return f.read()

    def test_window_types_sends_and_saves(self):
        s = self.window()
        s.type(f"post 127.0.0.1{self.at}/echo name=Ada\tage:=36\tX-A:1\n")
        self.wait_for(lambda: b"201" in self.run_it("history").stdout or b"200" in self.run_it("history").stdout, "the request in the history")
        s.settle()
        s.press("Ctrl", "Shift", "b")
        got = json.loads(s.copied())
        self.assertEqual((got["method"], got["headers"]["x-a"], json.loads(got["body"])), ("POST", "1", {"name": "Ada", "age": 36}))
        s.press("Ctrl", "Shift", "s")
        s.type("users/add\n")
        self.wait_for(lambda: self.saved("users/add"), "the saved file")
        self.assertTrue(self.saved("users/add").startswith(f"POST 127.0.0.1{self.at}/echo\nContent-Type: application/json\nX-A: 1\n\n{{"))
        self.assertEqual(s.titles[-1], "users/add - Curlew")
        self.assertEqual((s.close(), s.errors), (0, ""))

    def test_window_speaks_turkish(self):
        s = self.window()
        s.type("x.dev")
        s.press("Alt", "2")
        s.type("\nığşİçöü")
        s.press("Ctrl", "s")
        self.wait_for(lambda: self.saved("x.dev").endswith("ığşİçöü\n"), "Turkish letters in the file")

    def test_window_cancels_at_once(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/slow\n")
        time.sleep(0.5)
        start = time.monotonic()
        s.press("Escape")
        s.press("Ctrl", "n")
        s.type(f"127.0.0.1{self.at}/echo\n")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the next request")
        self.assertLess(time.monotonic() - start, 2)
        self.assertNotIn(b"/slow", self.run_it("history").stdout)

    def test_window_shows_events_as_they_come(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/events\n")
        time.sleep(1.4)
        s.press("Ctrl", "Shift", "b")
        got = s.copied()
        self.assertTrue(got.startswith("data: event-0\n\ndata: event-1\n"), got)
        # Another tab's request doesn't wait for it, and closing the tab ends it
        s.press("Ctrl", "n")
        s.type(f"127.0.0.1{self.at}/echo\n")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the other request")
        Handler.left = 0
        s.press("Ctrl", "Shift", "Tab"); s.settle()
        s.press("Ctrl", "w"); s.settle()
        s.press("d")  # it isn't saved, and needn't be
        self.wait_for(lambda: Handler.left, "the end of the events")

    def test_window_shows_a_page_as_markdown(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/page\n"); time.sleep(0.3)
        s.press("Ctrl", "Shift", "r"); s.settle(); s.press("Ctrl", "Shift", "b")
        text = f"# Hi\n\nOne **two** [three](http://127.0.0.1{self.at}/b)"
        self.assertEqual(s.copied(), text)
        self.assertEqual(s.close(), 0)
        s = self.window()  # It stays that way
        s.type(f"127.0.0.1{self.at}/page\n"); time.sleep(0.3)
        s.press("Ctrl", "Shift", "b"); self.assertEqual(s.copied(), text)
        s.press("Alt", "x"); s.type("p b\n"); s.settle(); s.press("Ctrl", "Shift", "b"); self.assertEqual(s.copied(), "two")
        # A method of one's own, from the end of the list
        s.press("Alt", "m")
        for _ in range(9): s.press("Down")
        s.press("Enter"); s.type("purge\n")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: b"PURGE" in self.run_it("history").stdout, "the PURGE")

    def test_window_holds_a_conversation(self):
        s = self.window()
        s.type(f"ws://127.0.0.1{self.at}/ws\n")
        self.wait_for(lambda: Handler.said == [], "the connection")
        s.press("Alt", "2"); s.type("\none")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: Handler.said == [(1, b"one")], "the first message")
        s.press("Back"); s.press("Back"); s.press("Back"); s.type("two")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: Handler.said[1:] == [(1, b"two")], "the second message")
        time.sleep(0.2); s.press("Ctrl", "Shift", "b")
        self.assertEqual(s.copied(), "← hello\n→ one\n← one\n→ two\n← two\n")
        if "CURLEW_PICTURE" in os.environ: s.settle(); s.png(os.environ["CURLEW_PICTURE"])
        Handler.left = 0
        s.press("Escape")
        self.wait_for(lambda: Handler.left, "the end of the conversation")
        self.assertEqual(Handler.said[-1], (8, b"\x03\xe8"))
        s.settle(); s.press("Ctrl", "Shift", "b"); self.assertIn("← two", s.copied())
        # An open one doesn't keep the window from closing
        Handler.said = None
        s.press("Ctrl", "Enter"); self.wait_for(lambda: Handler.said, "the connection")
        started = time.time()
        self.assertEqual((s.close(), s.errors), (0, "")); self.assertLess(time.time() - started, 2)

    def test_window_closes_while_a_proxy_is_slow(self):
        s = self.window(env={"http_proxy": f"http://127.0.0.1{self.at}"})
        s.type("http://a.test/slow\n"); time.sleep(0.3)
        started = time.time()
        self.assertEqual((s.close(), s.errors), (0, "")); self.assertLess(time.time() - started, 1.5)

    def test_window_brings_back_what_was_not_saved(self):
        self.run_it("import", "a", "curl https://x.dev/a")
        s = self.window()
        s.type("x.dev/new")
        s.press("Alt", "2")
        s.type("\nX-Key: s3cret")
        self.assertEqual((s.close(), s.errors), (0, ""))  # it doesn't ask
        self.assertEqual(os.stat(self.home + "/drafts").st_mode & 0o777, 0o600)
        s = self.window()
        s.press("Alt", "2"); s.press("Ctrl", "a"); s.press("Ctrl", "c")
        self.assertIn("X-Key: s3cret", s.copied())
        self.assertEqual(s.close(), 0)
        # Two windows keep out of each other's way
        a, b = self.window(), self.window()
        b.press("Ctrl", "n"); b.type("b.dev/two"); a.press("Ctrl", "n"); a.type("a.dev/one")
        self.assertEqual((b.close(), a.close()), (0, 0))
        kept = pathlib.Path(self.home, "drafts").read_text()
        self.assertTrue("b.dev/two" in kept and "a.dev/one" in kept, kept)
        os.remove(self.home + "/drafts")
        # A crash takes no more than the last second
        s = self.window()
        s.press("Ctrl", "n")
        s.type("y.dev/after")
        self.wait_for(lambda: b"y.dev/after" in pathlib.Path(self.home, "drafts").read_bytes(), "the draft on the disk")
        s.program.kill(); s.program.wait()
        s = self.window()
        s.settle(); s.press("Ctrl", "l"); s.press("Ctrl", "a"); s.press("Ctrl", "c")
        self.assertEqual(s.copied(), "y.dev/after")

    def test_window_follows_the_desktop(self):
        if sys.platform != "linux": self.skipTest("only Linux says it over D-Bus")
        bus, path = socket.socket(socket.AF_UNIX), self.home + "/bus"
        self.addCleanup(bus.close)
        bus.bind(path); bus.listen(1)
        message = lambda kind, head, body: struct.pack("<4BIII", 108, kind, 0, 1, len(body), 7, len(head)) + head.ljust((len(head) + 7) // 8 * 8, b"\0") + body
        word = lambda text: struct.pack("<I", len(text)) + text.encode() + b"\0" * (4 - len(text) % 4)
        s = self.window(env={"DBUS_SESSION_BUS_ADDRESS": "unix:path=" + path})
        peer, _ = bus.accept()
        asked = b""
        while not asked.endswith(b"color-scheme\0"): asked += peer.recv(4096)
        self.assertTrue(asked.startswith(b"\0AUTH EXTERNAL\r\n"))
        dark = s.pixel(5, 5)
        peer.sendall(b"DATA\r\nOK 0123\r\n" + message(2, b"x", b"\x01v\0\x01u\0\0\0" + struct.pack("<I", 2)))
        self.wait_for(lambda: s.pixel(5, 5) != dark, "the light theme")
        light = s.pixel(5, 5)
        peer.sendall(message(4, b"SettingChanged", word("org.freedesktop.appearance") + word("color-scheme") + b"\x01u\0\0" + struct.pack("<I", 1)))
        self.wait_for(lambda: s.pixel(5, 5) == dark, "the dark theme")
        peer.close(); s.settle()
        # The bus is gone, and the window neither spins nor changes
        spent = lambda: sum(map(int, pathlib.Path(f"/proc/{s.program.pid}/stat").read_text().split()[13:15]))
        before = spent(); time.sleep(0.5)
        self.assertLessEqual(spent() - before, 1)
        self.assertNotEqual(light, s.pixel(5, 5))

    def test_window_reads_and_writes_curl(self):
        s = self.window()
        s.clipboard = "curl -X PUT https://x.dev/a -H 'X-A: 1' -d '{\"a\":1}'"
        s.press("Ctrl", "v")
        s.press("Ctrl", "Shift", "c")
        got = self.wait_for(s.copied, "a command on the clipboard")
        self.assertTrue(got.startswith("curl -X PUT 'https://x.dev/a'"), got)

    def test_window_keeps_unsaved_work(self):
        self.run_it("import", "x", "curl https://x.dev/a")
        s = self.window("x")
        s.type("bc")
        s.press("Ctrl", "q")
        time.sleep(0.1)
        self.assertIsNone(s.program.poll())
        s.press("Escape")
        s.press("Ctrl", "s")
        self.wait_for(lambda: self.saved("x") == "GET https://x.dev/abc\n", "the change in the file")
        s.press("Ctrl", "q")
        self.assertEqual(s.program.wait(5), 0)

    def test_window_rests(self):
        s = self.window()
        time.sleep(0.2)
        def used():
            if sys.platform == "darwin": return subprocess.run(["ps", "-o", "cputime=", "-p", str(s.program.pid)], capture_output=True).stdout
            with open(f"/proc/{s.program.pid}/stat") as f: return sum(map(int, f.read().rsplit(")", 1)[1].split()[11:13]))
        before, frames = used(), s.frames
        time.sleep(1)
        self.assertEqual((used(), s.frames), (before, frames))

    def test_window_survives_a_monkey(self):
        r = random.Random(7)
        s = self.window()
        names = ["Enter", "Tab", "Escape", "Back", "Delete", "Left", "Up", "Right", "Down", "Home", "PageUp", "PageDown", "End", "F1", "F3", "F6"]
        s.clipboard = 'a\n\n{"ş": [1, "é"]}\t'
        s.type(f"127.0.0.1{self.at}/echo\n")
        for i in range(2500):
            if i % 250 == 0: s.resize(*r.choice([(560, 420), (959, 700), (960, 500), (1200, 760), (1900, 1000), (90, 60)]))
            pick, (w, h) = r.random(), s.size
            if pick < 0.5: s.key(r.choice(["a", "ş", "İ", " ", "=", ":", "{", '"', "{", "}", "?", "&", "1", "/"]))
            elif pick < 0.8: s.key(r.choice(names), r.choice([0, 0, 1, 4, 5]))
            elif pick < 0.88: s.key(r.choice("nphikebrazycxvlf+-zz"), r.choice([4, 4, 5]))
            else:
                x, y = r.randrange(w), r.randrange(h)
                for kind in r.choice([(4, 5), (4,), (5,), (6,)]): s.point(kind, x, y, r.choice([1, 1, 1, 4, 5]))
            if i % 50 == 0: s.settle(0.02)
        s.settle()
        self.assertIsNone(s.program.poll(), "the window stopped")

    def test_window_finds_in_the_answer(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/echo\n")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the request")
        s.settle()
        s.press("Ctrl", "f")
        s.type("PATH\n")
        s.press("Ctrl", "c")
        self.assertEqual(s.copied(), "path")
        s.press("F3")
        s.press("Shift", "F3")
        s.press("Ctrl", "f")
        s.type("not there")
        s.press("Escape")
        self.assertIsNone(s.program.poll())

    def test_window_wraps_scrolls_and_takes_words(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/long\n")
        self.wait_for(lambda: b"/long" in self.run_it("history").stdout, "the request")
        s.settle()
        x, y = 760, 196  # In the second line, which is wrapped over many rows
        s.click(x, y + 44)
        s.click(x, y + 44)
        s.press("Ctrl", "c")
        self.assertEqual(s.copied(), "word")
        # A selection over wrapped rows has no line breaks of its own
        s.press("Ctrl", "a")
        s.press("Ctrl", "c")
        self.assertEqual(s.copied(), "first\n" + "word " * 400 + "\nlast\n" + "x\n" * 200)
        top = bytes(s.pixels)
        s.click(1183, 700)  # Low on the scroll bar
        self.assertNotEqual(top, bytes(s.pixels))
        s.press("Alt", "z")
        s.press("Home")
        self.assertIsNone(s.program.poll())

    def test_window_grows_and_shows_the_whole_body_again(self):
        os.makedirs(self.home + "/requests")
        with open(self.home + "/requests/a.req", "w") as f: f.write("POST x.dev\nContent-Type: application/json\n\n{\n" + "".join(f'  "k{i}": {i},\n' for i in range(9)) + '  "z": 1\n}\n')
        s = self.window("a")
        s.move(400, 260)
        before = bytes(s.pixels)
        s.resize(1200, 330)
        for _ in range(6): s.click(400, 260, 5)
        s.resize(1200, 760)
        self.assertTrue(before == bytes(s.pixels), "the body stays scrolled")

    def test_window_tabs(self):
        for name in ("a", "b"): self.run_it("import", name, f"curl http://127.0.0.1{self.at}/{name}")
        log = lambda: self.run_it("history").stdout
        s = self.window("a")
        s.press("End")
        s.type("1")
        s.click(60, 84 + 26 + 8)  # b opens beside a
        s.press("End")
        s.type("2\n")
        self.wait_for(lambda: b"/b2" in log(), "the request of the second tab")
        s.click(330, 70)  # Back to a, as it was left
        s.press("Enter")
        self.wait_for(lambda: b"/a1" in log(), "the request of the first tab")
        s.press("Alt", "u")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: b"/a\n" in log() or b"/a " in log(), "the request as it was saved")
        s.press("Ctrl", "Tab")
        s.press("Ctrl", "s")
        self.wait_for(lambda: "/b2" in self.saved("b"), "the second tab in its file")
        s.press("Ctrl", "k")
        s.type("a\n")
        s.press("Alt", "g")
        s.press("Alt", "p")
        s.type("q=1 2")
        s.press("Ctrl", "s")
        self.wait_for(lambda: "/a?q=1%202" in self.saved("a"), "what the table wrote")
        s.press("Ctrl", "w")
        s.press("Ctrl", "w")
        self.assertIsNone(s.program.poll())
        s.press("Ctrl", "w")
        self.assertEqual(s.program.wait(5), 0)

    def test_window_folders_and_exchange(self):
        for name in ("a", "users/b"): self.run_it("import", name, f"curl http://127.0.0.1{self.at}/{name}")
        s = self.window("a")
        s.press("Ctrl", "Shift", "n")
        s.type("no")
        s.press("Escape")
        s.press("Ctrl", "Shift", "n")
        s.type("team\n")
        self.wait_for(lambda: os.path.isdir(f"{self.home}/requests/team"), "the folder")
        # Rows: users, users/b, a, team. The third one goes into the last
        s.point(4, 60, 84 + 2 * 26 + 8, 1)
        s.move(64, 84 + 2 * 26 + 18)
        s.move(64, 84 + 3 * 26 + 12)
        s.point(5, 64, 84 + 3 * 26 + 12, 1)
        self.wait_for(lambda: self.saved("team/a").startswith("GET "), "the request in its folder")
        self.assertFalse(os.path.exists(f"{self.home}/requests/a.req"))
        # Rows: users, users/b, team, team/a. The folder at the top goes below the other
        s.settle()
        s.point(4, 60, 84 + 8, 1)
        s.move(64, 84 + 20)
        s.move(64, 84 + 4 * 26 + 8)
        s.point(5, 64, 84 + 4 * 26 + 8, 1)
        order = pathlib.Path(self.home, "order")
        self.wait_for(lambda: order.read_text() == "users/b\nteam/\nteam/a\nusers/\n", "the new order")
        s.press("Ctrl", "Shift", "o")
        s.press("Ctrl", "a")
        s.type(f"{self.home}/out.json\n")
        self.wait_for(lambda: os.path.exists(f"{self.home}/out.json"), "the exported file")
        s.press("Ctrl", "o")
        s.press("Ctrl", "a")
        s.type(f"{self.home}/out.json\n")
        self.wait_for(lambda: self.saved("curlew/users/b") == self.saved("users/b"), "the imported requests")

    def test_window_sends_what_was_just_pasted(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/echo?old")
        s.clipboard = f"127.0.0.1{self.at}/echo?pasted"
        s.key("a", 4)
        # The clipboard's text comes a moment later than the next keys
        s.key("v", 4)
        for key in "x", "y", "Enter": s.key(key)
        self.wait_for(lambda: any("pastedxy" in a for a in Handler.paths), "the pasted address at the server")
        self.assertFalse(any("old" in a for a in Handler.paths))

    def test_window_collections_are_remembered(self):
        for name in ("a", "shop/b", "team/c"): self.run_it("import", name, f"curl http://127.0.0.1{self.at}/{name}")
        kept = lambda: pathlib.Path(self.home, "window").read_text()
        s = self.window("a")
        # Rows: shop, shop/b, team, team/c, a. The last one goes to the icon of team
        s.point(4, 100, 84 + 4 * 26 + 8, 1)
        s.move(96, 84 + 3 * 26 + 8)
        s.move(24, 56 + 2 * 40 + 20)
        s.point(5, 24, 56 + 2 * 40 + 20, 1)
        self.wait_for(lambda: self.saved("team/a").startswith("GET "), "the request in the collection")
        s.click(24, 56 + 40 + 20)
        self.wait_for(lambda: "only = shop\n" in kept(), "the collection in the settings")
        s.close()
        with open(self.home + "/window", "a") as f: f.write("colors = 5 shop\n")
        s = self.window()
        s.settle()
        s.close()
        self.assertIn("only = shop\n", kept())
        self.assertIn("colors = 5 shop\n", kept())

    def test_window_brings_in_an_api_and_sends_all_of_it(self):
        api = {"openapi": "3.0.0", "info": {"title": "Shop"}, "servers": [{"url": f"http://127.0.0.1{self.at}"}],
               "paths": {"/echo": {"get": {"summary": "read"}, "post": {"summary": "write", "requestBody": {"content": {"application/json": {"schema": {"properties": {"n": {"type": "integer"}}}}}}}}, "/status/500": {"get": {"summary": "bad"}}}}
        s = self.window()
        s.clipboard = json.dumps(api)
        s.press("Ctrl", "v")
        self.wait_for(lambda: '"n": 0' in self.saved("Shop/write"), "the pasted requests")
        with open(f"{self.home}/env/Shop.env") as f: self.assertIn("host = http://127.0.0.1", f.read())
        s.press("Alt", "s")
        s.press("Enter")
        self.wait_for(lambda: self.run_it("history").stdout.count(b"\n") == 3, "all three in the history")
        s.press("Escape")
        # What is open is there again the next time
        s.press("Ctrl", "p")
        s.type("read\n")
        s.press("Ctrl", "q")
        self.assertEqual(s.program.wait(5), 0)
        s = self.window()
        s.press("Ctrl", "Shift", "c")
        self.assertIn("/echo", s.copied())

    def test_window_has_many_senders_only_when_it_needs_them(self):
        os.makedirs(f"{self.home}/requests/f")
        for i in range(24): pathlib.Path(self.home, f"requests/f/{i:02}.req").write_text(f"GET http://127.0.0.1{self.at}/slow\n")
        s = self.window("f/00")
        threads = f"/proc/{s.program.pid}/task"
        if os.path.exists(threads): self.assertLess(len(os.listdir(threads)), 16)
        s.press("Alt", "s")
        start = time.monotonic()
        s.press("Enter")
        self.wait_for(lambda: self.run_it("history").stdout.count(b"/slow") == 24, "all of the folder", 1000)
        # Three seconds each, and one more or two for those that this small server lets in late. Eight at a time take nine
        self.assertLess(time.monotonic() - start, 7.5)

    def test_window_makes_a_request_in_parts(self):
        os.remove(self.home + "/window")
        s = self.window()
        s.type(f"127.0.0.1{self.at}/echo")
        s.press("Alt", "p")
        s.type("q=1\n")
        s.press("Tab")
        s.type("X-A:7")
        s.press("Alt", "l")  # Who asks: the first after "No auth"
        s.press("Down")
        s.press("Enter")
        s.type("secret")
        s.press("Tab")
        s.type('{"n": 1')
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the request")
        s.press("Ctrl", "Shift", "s")
        s.type("made\n")
        self.wait_for(lambda: self.saved("made") == f'POST 127.0.0.1{self.at}/echo?q=1\nX-A: 7\nAuthorization: Bearer secret\n\n{{"n": 1}}\n', "all four parts in the file")

    def test_window_keeps_cookies(self):
        s = self.window()
        s.type(f"127.0.0.1{self.at}/cookies?sid=1;Path=/\n")
        self.wait_for(lambda: '"sid"' in open(self.home + "/cookies").read(), "the cookie in the file")
        s.press("Alt", "o")
        s.type("127")
        s.settle()
        s.press("Escape")
        s.press("Escape")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: self.run_it("history").stdout.count(b"\n") >= 2, "the second request")
        s.press("Ctrl", "Shift", "b")
        self.assertIn('"cookie": "sid=1"', s.copied())

    def test_window_runs_a_script(self):
        os.remove(self.home + "/window")
        self.run_it("import", "login", f"curl http://127.0.0.1{self.at}/login -d '{{\"user\": \"ada\"}}'")
        s = self.window()
        s.type(f"127.0.0.1{self.at}/echo")
        s.press("Alt", "k")
        s.type("env.who = response.json().path\n")
        s.press("Alt", "k")
        s.type("run")
        s.press("Tab")
        s.type("lo")
        s.press("Tab")
        s.press("Ctrl", "Enter")
        self.wait_for(lambda: "who = /echo" in open(self.home + "/values.env").read(), "the value in the file")
        s.press("Ctrl", "Shift", "s")
        s.type("made\n")
        self.wait_for(lambda: self.saved("made") == f"GET 127.0.0.1{self.at}/echo\n# After: env.who = response.json().path\n# After: await run(\"login\")\n", "the script in the file")

    def test_window_makes_an_environment_and_uses_it(self):
        s = self.window()
        s.press("Ctrl", "e")
        s.type("dev\n")
        s.type(f"host = http://127.0.0.1{self.at}")
        s.press("Escape")
        s.type("{{host}}/echo\n")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the request")
        with open(f"{self.home}/env/dev.env") as f: self.assertEqual(f.read(), f"host = http://127.0.0.1{self.at}\n")
        # The request came back as it was, and the environment never got into it
        s.press("Ctrl", "Shift", "e")
        s.press("Ctrl", "s")
        s.press("Escape")
        s.press("Ctrl", "s")
        self.wait_for(lambda: self.saved("echo") == "GET {{host}}/echo\n", "the saved request")

    def test_window_renames_deletes_and_keeps_answers(self):
        self.run_it("import", "a", f"curl http://127.0.0.1{self.at}/echo")
        self.run_it("import", "b", "curl https://x.dev/b")
        s = self.window("a")
        s.press("Enter")
        self.wait_for(lambda: b"/echo" in self.run_it("history").stdout, "the request")
        s.settle()
        s.press("Ctrl", "Shift", "a")
        s.press("Enter")
        def kept():
            with open(f"{self.home}/echo.json") as f: return json.load(f)["path"]
        self.assertEqual(self.wait_for(kept, "the file"), "/echo")
        s.press("F2")
        s.type("ab\n")
        self.wait_for(lambda: self.saved("ab"), "the new name")
        s.press("Ctrl", "Shift", "s")
        s.type("b\n")  # Taken: only a second Enter replaces it
        time.sleep(0.1)
        self.assertIn("x.dev", self.saved("b"))
        s.press("Escape")
        s.press("Ctrl", "k")
        s.type("delete\n")
        s.press("Down")
        s.press("Enter")
        self.wait_for(lambda: self.run_it("list").stdout == b"b\n", "the request to be gone")

    def test_window_hears_from_the_disk(self):
        self.run_it("import", "deep/x", "curl https://x.dev/a")
        path = f"{self.home}/requests/deep/x.req"
        s = self.window("deep/x")
        frames = s.frames
        with open(path, "w") as f: f.write("GET https://x.dev/changed\n")
        self.wait_for(lambda: s.frames > frames, "a new picture")
        s.settle()
        s.press("Ctrl", "Shift", "c")
        self.assertEqual(self.wait_for(s.copied, "the command"), "curl 'https://x.dev/changed'")
        # Unsaved work is kept, and saving it wins
        s.type("/mine")
        with open(path, "w") as f: f.write("GET https://x.dev/theirs\n")
        time.sleep(0.2)
        s.press("Ctrl", "s")
        self.wait_for(lambda: self.saved("deep/x") == "GET https://x.dev/changed/mine\n", "the saved work")

    def test_window_shows_other_senders_at_once(self):
        self.run_it("import", "x", "curl https://x.dev/a")
        s = self.window()
        before = bytes(s.pixels)
        frames = s.frames
        self.run_it(self.at + "/echo")
        self.wait_for(lambda: s.frames > frames, "a new picture")
        s.settle()
        self.assertNotEqual(before, bytes(s.pixels))

    def updates(self):
        """A place with a newer version, whose installer only writes down where it would put it."""
        mark = self.home + "/mark"
        class Place(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                self.send_response(302 if self.path == "/latest" else 200)
                if self.path == "/latest": self.send_header("Location", "/releases/tag/v99.0.0")
                self.end_headers()
                if self.path == "/install.sh": self.wfile.write(f'#!/bin/sh\necho "${{CURLEW_BIN:-$CURLEW_APPS}} $CURLEW_FROM" > "{mark}"\n'.encode())
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Place)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        # Only a program with this name is replaced
        os.makedirs(self.home + "/bin")
        shutil.copy(PROGRAM, self.home + "/bin/curlew")
        return f"http://127.0.0.1:{server.server_port}", self.home + "/bin/curlew", pathlib.Path(mark)

    def test_update_puts_the_new_one_where_this_one_is(self):
        place, program, mark = self.updates()
        env = {**self.env, "CURLEW_UPDATES": place}
        done = subprocess.run([program, "update"], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.stdout, "curlew 99.0.0 is installed\n", done.stderr)
        self.assertEqual(mark.read_text().strip(), f"{os.path.realpath(self.home)}/bin {place}")
        other = shutil.copy(program, self.home + "/bin/mine")
        done = subprocess.run([other, "update"], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 1)
        self.assertIn("isn't named curlew", done.stderr)

    def test_window_finds_and_gets_a_new_version(self):
        place, program, mark = self.updates()
        s = Screen(program, env={"CURLEW_HOME": self.home, "HOME": self.home, "CURLEW_UPDATES": place})
        self.addCleanup(s.close)
        s.settle()
        self.wait_for(lambda: "looked = " in pathlib.Path(self.home, "window").read_text(), "the daily look")
        time.sleep(0.3)
        s.settle()
        if os.environ.get("CURLEW_PICTURE"): s.png(os.environ["CURLEW_PICTURE"])
        self.assertFalse(mark.exists())
        s.click(1048, 745)
        self.wait_for(mark.exists, "the installer")
        # What the installer would have done: another program is at that place now
        again = pathlib.Path(self.home, "again")
        new = pathlib.Path(self.home, "new")
        new.write_text(f'#!/bin/sh\necho "$@" > "{again}"\n')
        new.chmod(0o755)
        time.sleep(0.3)
        s.settle()
        os.replace(new, program)
        s.click(1048, 745)
        self.wait_for(lambda: again.exists() and again.read_text() == "window\n", "the new one")
        self.assertEqual(s.program.wait(5), 0)

    def test_window_fits_dense_screens_and_remembers(self):
        s = self.window(settings="Xft.dpi:\t192\n")
        self.assertEqual(s.size, (2400, 1520))
        self.assertEqual(s.pixel(2000, 100), "#0f1917")
        s.click(2280, 60)  # Send, where it would be at 100% times two
        self.wait_for(lambda: s.frames > 3, "a picture")
        for _ in range(4): s.press("Ctrl", "-")
        s.press("Ctrl", "Shift", "d")
        s.close()
        s = self.window(settings="Xft.dpi:\t192\n")
        self.assertEqual((s.size, s.pixel(1000, 60)), ((1200, 760), "#f1eadb"))
        self.assertIn("size = 100\n", pathlib.Path(self.home, "window").read_text())
        # One step is a quarter, and 0 is the screen's own size again
        s.press("Ctrl", "+")
        s.close()
        s = self.window(settings="Xft.dpi:\t192\n")
        self.assertEqual(s.size, (1500, 950))
        s.press("Ctrl", "0")
        s.close()
        self.assertEqual(self.window(settings="Xft.dpi:\t144\n").size, (1800, 1140))

    def test_window_without_a_display(self):
        for display, words in (("", b"DISPLAY isn't set"), ("far:0", b"isn't on this machine"), ("/nowhere", b"display /nowhere")):
            got = subprocess.run([PROGRAM, "window"], env={**os.environ, "DISPLAY": display, "CURLEW_X11": "1"}, capture_output=True, timeout=10)
            self.assertEqual(got.returncode, 1)
            self.assertIn(words, got.stderr)


if __name__ == "__main__":
    unittest.main()
