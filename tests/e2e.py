#!/usr/bin/env python3
"""Runs the real program against a server on this machine.

    python3 tests/e2e.py ./curlew

Covers what the unit tests can't: sockets, pipes, a terminal, exit codes and the MCP session.
"""
import gzip, http.server, json, os, pty, signal, subprocess, sys, tempfile, threading, unittest

PROGRAM = os.path.abspath(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else os.path.abspath("curlew")
BIG = bytes(range(256)) * 4096 * 20  # 20 MB


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def reply(self, status, body=b"", **headers):
        self.send_response(status)
        for name, value in headers.items(): self.send_header(name.replace("_", "-"), value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "HEAD": return
        try: self.wfile.write(body)
        except ConnectionError: self.close_connection = True  # One test hangs up on purpose

    def answer(self):
        sent = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        path = self.path.split("?")[0]
        if path == "/big": return self.reply(200, BIG)
        if path == "/gzip": return self.reply(200, gzip.compress(b"unpacked"), Content_Encoding="gzip")
        if path == "/moved": return self.reply(302, Location="/echo")
        if path.startswith("/status/"): return self.reply(int(path[8:]), b"oops")
        if path == "/escape": return self.reply(200, b"a\x1b[2Jb", Content_Type="text/plain")
        if path == "/chunked":
            self.send_response(200); self.send_header("Transfer-Encoding", "chunked"); self.end_headers()
            for part in (b"one ", b"two"): self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
            return self.wfile.write(b"0\r\n\r\n")
        told = {"method": self.command, "path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": sent.decode()}
        self.reply(200, json.dumps(told).encode(), Content_Type="application/json")

    protocol_version = "HTTP/1.1"
    do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = answer


class EndToEnd(unittest.TestCase):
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

    def run_it(self, *args, code=0, stdin=b""):
        done = subprocess.run([PROGRAM, *args], input=stdin, capture_output=True, env=self.env, timeout=30)
        self.assertEqual(done.returncode, code, done.stderr.decode())
        return done

    def echo(self, *args, **more): return json.loads(self.run_it(*args, **more).stdout)

    def in_terminal(self, *args):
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

    def test_stdin_body(self):
        self.assertEqual(self.echo(self.at + "/echo", "-d", "@-", stdin="çay".encode())["body"], "çay")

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
        self.assertIn(child.wait(30), (0, -signal.SIGPIPE))
        self.assertEqual(errors, b"")

    def test_redirects_only_with_follow(self):
        self.assertTrue(self.run_it("-i", self.at + "/moved").stdout.startswith(b"HTTP 302"))
        self.assertEqual(self.echo("-L", self.at + "/moved")["path"], "/echo")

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


if __name__ == "__main__":
    unittest.main()
