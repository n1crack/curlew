<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img src="docs/assets/wordmark-light.svg" alt="Curlew" width="420">
  </picture>
</p>

<p align="center">A small, fast API client for your terminal and your AI agents. Written in <a href="https://github.com/anomalyco/blood">Blood</a>.</p>

```sh
curlew api.example.com/users name=Ada age:=36
```

> **Early software.** Curlew's TLS comes from Blood's own library, which has had no independent security audit. Don't send production keys through it yet.

## Why Curlew

- **Light.** One 2.7 MB file that needs only the C library. No browser engine, runtime or background service.
- **Quick.** It starts in about a millisecond and was faster than curl in [our tests](#benchmarks).
- **Your requests are text files.** They live in a `.curlew` folder, read well in a diff and go in Git with your code.
- **Ready for AI agents.** A built-in MCP server lets an agent call your API without ever being told your keys.
- **No account.** Nothing is synced, and Curlew sends no usage data.

## Benchmarks

Nine command-line API clients, one machine, the same requests. Lower is better everywhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-time-dark.svg">
  <img src="docs/assets/bench-time-light.svg" alt="Bar chart: time for one GET request. The numbers are in the table below." width="760">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-memory-dark.svg">
  <img src="docs/assets/bench-memory-light.svg" alt="Bar chart: peak memory for one GET request. The numbers are in the table below." width="760">
</picture>

| | GET | POST | 50 MB download | 1 MB JSON, coloured | Peak memory, GET | Peak memory, 50 MB |
|---|---:|---:|---:|---:|---:|---:|
| **Curlew** | **3.5 ms** | **1.9 ms** | **17.7 ms** | **49.8 ms** | **4.0 MB** | **4.5 MB** |
| wget | 5.7 ms | 3.2 ms | 20.0 ms | n/a | 6.0 MB | 6.0 MB |
| curl | 8.9 ms | 5.8 ms | 22.1 ms | n/a | 12.5 MB | 12.7 MB |
| xh | 11.3 ms | 6.9 ms | 67.7 ms | 563 ms | 6.7 MB | 57.2 MB |
| curlie | 12.4 ms | 7.7 ms | 23.3 ms | 59.3 ms | 12.5 MB | 12.6 MB |
| Restish | 44.4 ms | 27.5 ms | 703 ms | 4,327 ms | 27.9 MB | 608 MB |
| HTTPie | 302 ms | 234 ms | 285 ms | 768 ms | 43.2 MB | 43.7 MB |
| Newman (Postman) | 778 ms | 655 ms | n/a | n/a | 150 MB | n/a |
| Bruno CLI | 1,460 ms | 1,129 ms | n/a | n/a | 248 MB | n/a |

- **A small GET takes 3.5 ms**, start to finish: 2.6 times faster than curl, 87 times faster than HTTPie and 224 times faster than Newman.
- **A 50 MB download needs 4.5 MB of memory**, because Curlew passes the data on as it arrives.
- **1 MB of JSON is formatted and coloured in 49.8 ms**; HTTPie takes 768 ms.
- **The MCP server sits at 3.9 MB** and answers a tool call, request included, in 0.5 ms.

These are medians on Linux x86-64 under WSL2, against a server on the same machine. Over the internet, the network decides most of the time. Newman and Bruno CLI are test runners that load a whole collection, so they do more than send one request. "n/a" means the tool has no comparable mode.

[All results, versions and method](docs/BENCHMARKS.md). Run it yourself: `python3 bench/run.py ./curlew`

## Install

Curlew runs on **Linux x86-64** today, including WSL2. Windows and macOS are planned; see the [roadmap](docs/ROADMAP.md).

There are no prebuilt downloads yet. To build it you need [Blood](https://github.com/anomalyco/blood#get-started) and Clang 16 or newer:

```sh
git clone https://github.com/n1crack/curlew.git
cd curlew
blood build curlew.main -o ./curlew
```

The project pins its Blood version, and `blood` downloads it if you don't have it.

## Send a request

```sh
curlew example.com                             # GET
curlew :3000/users                             # http://localhost:3000/users
curlew :3000/users name=Ada admin:=true        # POST with a JSON body
curlew PUT :3000/users/7 -d @user.json         # body from a file
curlew :3000/login user=ada pass=x -f          # a form
curlew :3000/search q==curlew page==2          # query parameters
curlew :3000/me --bearer "$TOKEN" X-Trace:1    # a token and a header
```

| Write | To send |
|---|---|
| `Name:value` | a header |
| `key=text` | a JSON string, or a form field with `-f` |
| `key:=json` | a JSON number, boolean, list or object |
| `key==value` | a query parameter |

In a terminal you see the status, time, size, headers and a coloured body. In a pipe you get the body alone, byte for byte:

```sh
curlew api.github.com/repos/n1crack/curlew | jq .full_name
```

`--fail` exits with 4 for a 4xx answer and 5 for a 5xx one, which is handy in scripts. `curlew --help` lists every option.

## Save requests

```sh
curlew POST '{{host}}/users' name=Ada --save users/add
curlew run users/add --env dev
curlew list
```

A saved request is a file you can edit by hand, `.curlew/requests/users/add.req`:

```
POST {{host}}/users
Content-Type: application/json

{"name":"Ada"}
```

Values for `{{variables}}` come from an environment, or from `--var host=...`:

```sh
# .curlew/env/dev.env
host = http://localhost:3000

# .curlew/env/dev.secret.env: wins over dev.env. Keep it out of Git
token = abc123
```

A variable without a value stops the request; it is never sent empty.

Curlew uses the nearest `.curlew` folder, starting in the current one and going up, so run `mkdir .curlew` once in your project. Without one, it uses `~/.config/curlew`. Add `.curlew/env/*.secret.env` to your `.gitignore`.

## From and to cURL

```sh
curlew import users/list "curl 'https://api.example.com/users' -H 'Accept: application/json'"
curlew run users/list --curl
```

An option Curlew can't honour, such as a file upload, is an error instead of a request that quietly does something else. `--curl` fills in variables, so its output can contain your keys.

## AI agents (MCP)

Curlew speaks the [Model Context Protocol](https://modelcontextprotocol.io). To add it to Claude Code:

```sh
claude mcp add curlew -- /path/to/curlew mcp --env dev
```

| Tool | What it does |
|---|---|
| `send_request` | Sends a request the agent writes, without your variables |
| `run_saved` | Sends one of your saved requests, with variables filled in |
| `list_saved`, `show_saved` | Shows saved requests, and variables by name only |
| `history` | Shows recent requests |
| `save_request` | Saves a request; only with `--write` |

What this protects, and what it doesn't:

- Curlew never tells the agent a variable's value. A server that echoes your key back in its answer still would.
- Without `--write`, the agent can't change a saved request through Curlew. If it can edit files in your project some other way, it can still point a saved request at a different host.
- `send_request` reaches any address your machine can, including your local network.

## What it stores

`~/.local/state/curlew/history.jsonl` holds the time, method, address, status, duration and size of each request. The query string, user name, headers and bodies are left out.

## Known limits

- HTTPS needs a server with TLS 1.3. Servers that stop at TLS 1.2 fail with a handshake error.
- HTTP/1.1 over IPv4 only, with a new connection for each request.
- Answers shown in a terminal or read with `--include` or `--follow` are held in memory, up to 64 MB. Piped ones are streamed.
- No file uploads, live streams, WebSockets, GraphQL helpers or proxies yet.
- No desktop window yet. It's next on the [roadmap](docs/ROADMAP.md).

## Development

`tools/check.sh` runs every check: unit tests, lint, build, end-to-end tests and the size budget. CI runs the same script.

```sh
tools/check.sh
python3 bench/run.py ./curlew --quick
```

| File | Contents |
|---|---|
| `src/main.blood` | The commands |
| `src/cli.blood` | Command-line options and the help text |
| `src/output.blood` | Answers in a terminal or a pipe |
| `src/request.blood` | Requests, their file format, variables |
| `src/items.blood` | `key=value` items |
| `src/curl.blood` | cURL import and export |
| `src/send.blood` | Sending and timing |
| `src/store.blood` | Saved requests, environments, history |
| `src/mcp.blood` | MCP server |
| `src/paint.blood` | Colours, sizes, safe terminal text |
| `tests/e2e.py` | The real program against a local server |
| `bench/` | Benchmarks and their charts |

## The name

A curlew is a wading bird with a long, curved bill. It flies a long way and comes back, like a request, and its name starts with `curl`.

## License

[MIT](LICENSE)
