#!/usr/bin/env python3
"""Takes the pictures of the window for the docs: tools/screenshot.py ./curlew

This is the real program, driven on the tests' pretend display, against a server made up here.
"""
import http.server, json, os, subprocess, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + "/tests")
from screen import Screen

ORDER = {"id": 1042, "status": "packed", "customer": {"name": "Ada Lovelace", "city": "London"}, "items": [{"sku": "TEA-01", "count": 2, "price": 6.5}, {"sku": "CUP-07", "count": 1, "price": 12}],
         "total": 25, "gift": True, "note": None}


class Shop(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def answer(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        time.sleep(0.02)
        body = json.dumps(ORDER).encode()
        self.send_response(404 if "/coupons" in self.path else 201 if self.command == "POST" else 200)
        for name, value in (("Content-Type", "application/json"), ("Content-Length", str(len(body)))): self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_DELETE = do_PATCH = answer


def fill(folder):
    """Starts the server and makes a project with requests and some history; returns its folder and the server's address."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    program = os.path.abspath(sys.argv[1])
    home = folder + "/shop/.curlew"
    files = {
        "env/dev.env": f"host=http://127.0.0.1:{server.server_port}\n", "env/live.env": "host=https://shop.example\n", "env/dev.secret.env": "token=demo\n",
        "requests/login.req": "POST {{host}}/login\n\n{\"user\": \"ada\"}\n", "requests/orders/list.req": "GET {{host}}/orders?status=packed\n", "requests/orders/remove.req": "DELETE {{host}}/orders/1042\n",
        "requests/orders/add.req": 'POST {{host}}/orders\nAuthorization: Bearer {{token}}\nContent-Type: application/json\n\n{\n  "customer": "ada",\n  "items": [\n    {"sku": "TEA-01", "count": 2},\n    {"sku": "CUP-07", "count": 1}\n  ],\n  "gift": true\n}\n',
    }
    for name, text in files.items():
        os.makedirs(os.path.dirname(f"{home}/{name}"), exist_ok=True)
        with open(f"{home}/{name}", "w") as f: f.write(text)
    env = {**os.environ, "CURLEW_HOME": home}
    run = lambda *args, **more: subprocess.run([program, *args], env=env, capture_output=True, **more)
    host = f"http://127.0.0.1:{server.server_port}"
    run(host + "/orders?status=packed")
    calls = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}]
    calls += [{"id": 2 + i, "method": "tools/call", "params": {"name": "send_request", "arguments": {"url": host + path}}} for i, path in enumerate(("/coupons/9", "/orders/1042"))]
    run("mcp", input="".join(json.dumps({"jsonrpc": "2.0", **c}) + "\n" for c in calls).encode())
    return home, host


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        home, _ = fill(folder)
        s = Screen(os.path.abspath(sys.argv[1]), "orders/add", "--env", "dev", env={"CURLEW_HOME": home}, size=(1200, 760))
        s.settle()
        s.press("Enter")
        time.sleep(0.4)
        s.settle()
        s.png(ROOT + "/docs/assets/window-dark.png")
        s.press("Ctrl", "Shift", "d")
        s.png(ROOT + "/docs/assets/window-light.png")
        print("closed with", s.close(), s.errors)
