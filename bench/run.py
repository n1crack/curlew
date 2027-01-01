#!/usr/bin/env python3
"""Compare Curlew with other command-line HTTP clients on this machine.

    python3 bench/run.py ./curlew [--tool curl=/usr/bin/curl] [--tool http=...] [--quick] [--out FOLDER]

`--out` writes every single run to runs.csv, the medians to medians.json, and the machine and versions to machine.json.
`--benchexec` measures again with BenchExec, which reads CPU time and memory from the kernel's control groups.

Known tools: curl, wget, xh, curlie, hurl, http (HTTPie), restish, newman (Postman), bru (Bruno).
Tools on PATH are found by themselves.
Everything talks to a small server inside this script, so the network plays no part.
Runs of the tools are interleaved, and every number is a median. Needs Linux and /usr/bin/time.
"""
import argparse, csv, datetime, http.server, json, logging, os, platform, pty, resource, shutil, statistics, subprocess, sys, tempfile, threading, time

SMALL = json.dumps({"id": 7, "name": "Ada", "admin": True}).encode()
ROWS = json.dumps([{"id": i, "name": f"user {i}", "email": f"user{i}@example.com", "score": i * 1.5, "active": i % 2 == 0, "tags": ["a", "b"]} for i in range(9500)]).encode()
BLOB = b"\1" * (50 * 1024 * 1024)
PAGES = {"/small": ("application/json", SMALL), "/rows": ("application/json", ROWS), "/blob": ("application/octet-stream", BLOB)}


class Server(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def reply(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        kind, body = PAGES[self.path]
        head = f"HTTP/1.1 200 OK\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
        self.wfile.write(head + body if len(body) < 4096 else head)
        if len(body) >= 4096: self.wfile.write(body)
        self.close_connection = True

    do_GET = do_POST = reply

# A tool that has used this much time in one test, over at least 7 runs, sits the rest out.
SLOW_MS = 3000

# How each tool is asked for the same thing. {u} is the server's address.
TOOLS = {
    "curlew": {"start": ["--version"], "get": ["{u}/small"], "post": ["{u}/small", "name=Ada", "age:=36"], "big": ["{u}/blob"], "pretty": ["{u}/rows"]},
    "curl": {"start": ["--version"], "get": ["-s", "{u}/small"], "post": ["-s", "{u}/small", "--json", '{"name":"Ada","age":36}'], "big": ["-s", "{u}/blob"]},
    "xh": {"start": ["--version"], "get": ["--ignore-stdin", "{u}/small"], "post": ["--ignore-stdin", "{u}/small", "name=Ada", "age:=36"], "big": ["--ignore-stdin", "{u}/blob"], "pretty": ["--ignore-stdin", "{u}/rows"]},
    "http": {"start": ["--version"], "get": ["--ignore-stdin", "{u}/small"], "post": ["--ignore-stdin", "{u}/small", "name=Ada", "age:=36"], "big": ["--ignore-stdin", "{u}/blob"], "pretty": ["--ignore-stdin", "{u}/rows"]},
    "restish": {"start": ["--version"], "get": ["get", "{u}/small"], "post": ["post", "{u}/small", "name: Ada, age: 36"], "big": ["get", "{u}/blob"], "pretty": ["get", "{u}/rows"]},
    "wget": {"start": ["--version"], "get": ["-qO-", "{u}/small"], "post": ["-qO-", "--header", "Content-Type: application/json", "--post-data", '{"name":"Ada","age":36}', "{u}/small"], "big": ["-qO-", "{u}/blob"]},
    "curlie": {"start": ["version"], "get": ["-s", "{u}/small"], "post": ["-s", "{u}/small", "name=Ada", "age:=36"], "big": ["-s", "{u}/blob"], "pretty": ["-s", "{u}/rows"]},
    "hurl": {"start": ["--version"], "get": ["{h}/get.hurl"], "post": ["{h}/post.hurl"]},
    # These run saved collections; they have no way to send a single request from the command line.
    "newman": {"start": ["--version"], "get": ["run", "{h}/get.json"], "post": ["run", "{h}/post.json"]},
    "bru": {"start": ["--version"], "get": ["run", "get.bru"], "post": ["run", "post.bru"]},
}
TITLES = {"start": "Start and exit", "get": "GET, small JSON", "post": "POST, small JSON", "big": "GET, 50 MB", "pretty": "GET, 1 MB JSON, coloured in a terminal"}


def write_collections(home, url):
    """The same GET and POST in the file formats of Hurl, Postman and Bruno."""
    body = '{"name":"Ada","age":36}'
    def put(name, text): open(os.path.join(home, name), "w").write(text)
    put("get.hurl", f"GET {url}/small\n")
    put("post.hurl", f"POST {url}/small\nContent-Type: application/json\n{body}\n")
    for name, method in (("get", "GET"), ("post", "POST")):
        req = {"method": method, "url": url + "/small"}
        if method == "POST": req |= {"header": [{"key": "Content-Type", "value": "application/json"}], "body": {"mode": "raw", "raw": body}}
        put(name + ".json", json.dumps({"info": {"name": name, "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"}, "item": [{"name": name, "request": req}]}))
    put("bruno.json", '{"version":"1","name":"bench","type":"collection"}')
    put("get.bru", f"meta {{\n  name: get\n  type: http\n  seq: 1\n}}\n\nget {{\n  url: {url}/small\n  body: none\n  auth: none\n}}\n")
    put("post.bru", f"meta {{\n  name: post\n  type: http\n  seq: 2\n}}\n\npost {{\n  url: {url}/small\n  body: json\n  auth: none\n}}\n\nbody:json {{\n  {body}\n}}\n")


def in_terminal(cmd, env):
    """Runs cmd with a terminal as its output; returns (seconds, bytes shown)."""
    master, slave = pty.openpty()
    t = time.perf_counter()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=slave, stderr=subprocess.DEVNULL, env=env)
    os.close(slave)
    n = 0
    while True:
        try: part = os.read(master, 1 << 16)
        except OSError: break
        if not part: break
        n += len(part)
    code = p.wait()
    took = time.perf_counter() - t
    os.close(master)
    return took, n, code


def piped(cmd, env):
    t = time.perf_counter()
    code = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env).returncode
    return time.perf_counter() - t, None, code


def peak(cmd, env, terminal):
    """Peak memory in MB. /usr/bin/time is a tiny parent, so this script's own memory doesn't count."""
    with tempfile.NamedTemporaryFile("r") as f:
        (in_terminal if terminal else piped)(["/usr/bin/time", "-o", f.name, "-f", "%M", *cmd], env)
        return int(f.read().split()[-1]) / 1024


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (r.ru_utime + r.ru_stime) * 1000


def machine(paths, env):
    """What someone needs to compare their numbers with these."""
    def first(*cmd):
        done = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
        return (done.stdout or done.stderr).strip().split("\n")[0]
    with open("/proc/cpuinfo") as f: cpus = [line.split(":", 1)[1].strip() for line in f if line.startswith("model name")]
    with open("/proc/meminfo") as f: memory = int(f.readline().split()[1]) // 1024
    return {"date": datetime.date.today().isoformat(), "cpu": cpus[0] if cpus else platform.machine(), "threads": os.cpu_count(), "memory_mb": memory, "kernel": platform.release(), "python": platform.python_version(),
            "versions": {n: first(p, *TOOLS[n]["start"]) for n, p in paths.items()}}


def second_opinion(paths, home, url, env, runs, rows):
    """The same requests, measured by BenchExec. `true` does nothing, so it shows what measuring itself costs."""
    try: from benchexec.runexecutor import RunExecutor
    except ImportError: sys.exit("BenchExec isn't installed for this Python: pip install benchexec")
    logging.disable(logging.WARNING)
    judge, out = RunExecutor(use_namespaces=False), {}
    for case in ("get", "post", "big"):
        cmds = {"true": ["/bin/true"]} | {n: [p, *(x.replace("{u}", url).replace("{h}", home) for x in TOOLS[n][case])] for n, p in paths.items() if case in TOOLS[n]}
        seen = {n: [] for n in cmds}
        for i in range(runs + 1):
            for n, c in cmds.items():
                if len(seen[n]) >= 7 and sum(s[1] for s in seen[n]) > SLOW_MS: continue
                got = judge.execute_run(c, os.devnull, environments={"keepEnv": {}, "newEnv": env}, workingDir=home)
                if "exitcode" not in got or got["exitcode"].raw != 0: sys.exit(f"{n} failed on {case} under BenchExec: {got}")
                if "memory" not in got or "cputime" not in got: sys.exit("BenchExec can't use control groups here. Start this with: systemd-run --user --scope -p Delegate=yes python3 bench/run.py ...")
                if i:
                    seen[n].append((float(got["cputime"]) * 1000, float(got["walltime"]) * 1000, float(got["memory"]) / 1048576))
                    rows.append(["benchexec", case, n, len(seen[n]), *(round(v, 3) for v in (seen[n][-1][1], seen[n][-1][0], seen[n][-1][2]))])
        print(f"\n{TITLES[case]}, by BenchExec", flush=True)
        for n, all in seen.items():
            work, wall, mb = (statistics.median(column) for column in zip(*all))
            out.setdefault(case, {})[n] = {"cpu_ms": work, "wall_ms": wall, "mb": mb, "runs": len(all)}
            print(f"  {n:8} {work:8.1f} ms CPU   {mb:7.1f} MB   {len(all):3} runs   ({wall:.1f} ms with BenchExec's own work)", flush=True)
    return out


def mcp(path, env, url, calls):
    """Idle memory of the MCP server, and the median round trip of one send_request call."""
    p = subprocess.Popen([path, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
    def ask(i, method, params):
        p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n").encode()); p.stdin.flush()
        return json.loads(p.stdout.readline())
    ask(0, "initialize", {})
    times = []
    for i in range(calls):
        t = time.perf_counter()
        r = ask(i + 1, "tools/call", {"name": "send_request", "arguments": {"url": url + "/small"}})
        times.append(time.perf_counter() - t)
        assert "HTTP 200" in r["result"]["content"][0]["text"], r
    status = open(f"/proc/{p.pid}/status").read()
    rss = int(status.split("VmRSS:")[1].split()[0]) / 1024
    p.stdin.close(); p.wait()
    return rss, statistics.median(times) * 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("curlew"); ap.add_argument("--tool", action="append", default=[]); ap.add_argument("--quick", action="store_true"); ap.add_argument("--out"); ap.add_argument("--benchexec", action="store_true"); ap.add_argument("--only", choices=[*TITLES, "mcp"], action="append")
    a = ap.parse_args()
    if a.out: a.out = os.path.abspath(a.out)
    paths = {"curlew": os.path.abspath(a.curlew)}
    given = dict(t.split("=", 1) for t in a.tool)
    for name in list(TOOLS)[1:]:
        if found := given.get(name) or shutil.which(name): paths[name] = os.path.abspath(found)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}"
    home = tempfile.mkdtemp(prefix="curlew-bench-")
    env = {"PATH": os.environ["PATH"], "HOME": home, "TERM": "xterm-256color", "LANG": "C.UTF-8", "NO_PROXY": "*"}
    for n, p in paths.items():
        if os.path.realpath(p).startswith("/mnt/"): print(f"Note: {n} is on a Windows disk, which makes it start slowly. Copy it to a Linux one first.")
    write_collections(home, url)
    os.chdir(home)  # Bruno only runs inside its collection
    out, rows = {}, []
    for case, title in TITLES.items():
        if a.only and case not in a.only: continue
        runs = {"start": 60, "get": 60, "post": 60, "big": 40, "pretty": 15}[case]
        if a.quick: runs = max(3, runs // 5)
        cmds = {n: [p, *(x.replace("{u}", url).replace("{h}", home) for x in TOOLS[n][case])] for n, p in paths.items() if case in TOOLS[n]}
        run = in_terminal if case == "pretty" else piped
        took = {n: [] for n in cmds}
        work = {n: [] for n in cmds}
        for i in range(runs + 1):
            for n, c in cmds.items():
                if len(took[n]) >= 7 and sum(took[n]) > SLOW_MS: continue
                before = cpu()
                t, shown, code = run(c, env)
                if code != 0: sys.exit(f"{n} failed on {case} (exit {code}): {' '.join(c)}")
                if case == "pretty" and shown < len(ROWS): sys.exit(f"{n} showed only {shown} bytes on {case}")
                if i:  # the first round only warms the disk cache
                    took[n].append(t * 1000)
                    work[n].append(cpu() - before)
                    rows.append(["run.py", case, n, len(took[n]), round(took[n][-1], 3), round(work[n][-1], 3), ""])
        print(f"\n{title}", flush=True)
        for n, c in cmds.items():
            peaks = [peak(c, env, case == "pretty") for _ in range(3 if statistics.median(took[n]) > 200 else 5)]
            rows += [["time", case, n, i + 1, "", "", round(mb, 3)] for i, mb in enumerate(peaks)]
            mb = statistics.median(peaks)
            r = out.setdefault(case, {})[n] = {"ms": statistics.median(took[n]), "mb": mb, "cpu_ms": statistics.median(work[n]), "runs": len(took[n])}
            print(f"  {n:8} {r['ms']:8.1f} ms   {r['mb']:7.1f} MB   {r['cpu_ms']:7.1f} ms CPU   {len(took[n]):3} runs", flush=True)
    if not a.only or "mcp" in a.only:
        rss, ms = mcp(paths["curlew"], env, url, 20 if a.quick else 200)
        out["mcp"] = {"idle_mb": rss, "call_ms": ms}
        print(f"\nMCP server: {rss:.1f} MB after the calls, {ms:.2f} ms per request")
    if a.benchexec: out["benchexec"] = second_opinion(paths, home, url, env, 5 if a.quick else 20, rows)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        with open(a.out + "/runs.csv", "w", newline="") as f:
            table = csv.writer(f, lineterminator="\n")
            table.writerow(["measured_by", "test", "tool", "run", "time_ms", "cpu_ms", "peak_memory_mb"])
            table.writerows(rows)
        for name, what in (("medians", out), ("machine", machine(paths, env))):
            with open(f"{a.out}/{name}.json", "w") as f: json.dump(what, f, indent=1); f.write("\n")
    shutil.rmtree(home)


main()
