<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img src="docs/assets/wordmark-light.svg" alt="Curlew" width="420">
  </picture>
</p>

<p align="center">A small, fast API client: a desktop window, a command line and an MCP server in one file. Written in <a href="https://github.com/anomalyco/blood">Blood</a>.</p>

```sh
curlew api.example.com/users name=Ada age:=36
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/window-dark.png">
  <img src="docs/assets/window-light.png" alt="The Curlew window: saved requests and history on the left, a POST request in the middle, and its coloured JSON answer on the right.">
</picture>

> **Early software.** Curlew's TLS comes from Blood's own library, which has had no independent security audit. Don't send production keys through it yet.

## Why Curlew

- **Light.** One 3.3 MB file that needs only the C library. No browser engine, runtime or background service.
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
| **Curlew** | **2.2 ms** | **2.1 ms** | **13.4 ms** | **48.2 ms** | **4.6 MB** | **5.1 MB** |
| wget | 3.4 ms | 3.2 ms | 16.2 ms | n/a | 6.1 MB | 6.1 MB |
| curl | 6.1 ms | 5.9 ms | 17.0 ms | n/a | 12.5 MB | 12.7 MB |
| xh | 7.3 ms | 7.1 ms | 54.8 ms | 546 ms | 6.7 MB | 57.2 MB |
| curlie | 8.0 ms | 7.8 ms | 19.4 ms | 57.2 ms | 12.5 MB | 12.6 MB |
| Restish | 28.5 ms | 27.3 ms | 727 ms | 4,314 ms | 28.3 MB | 536 MB |
| HTTPie | 230 ms | 221 ms | 234 ms | 919 ms | 40.3 MB | 40.3 MB |
| Newman (Postman) | 671 ms | 634 ms | n/a | n/a | 149 MB | n/a |
| Bruno CLI | 1,102 ms | 1,070 ms | n/a | n/a | 248 MB | n/a |

- **A small GET takes 2.2 ms**, start to finish: about 3 times faster than curl, 100 times faster than HTTPie and 300 times faster than Newman.
- **A 50 MB download needs 5.1 MB of memory**, because Curlew passes the data on as it arrives.
- **1 MB of JSON is formatted and coloured in 48 ms**; HTTPie takes 919 ms.
- **The MCP server sits at 4.4 MB** and answers a tool call, request included, in 0.5 ms.

These are medians on Linux x86-64 under WSL2, against a server on the same machine. Over the internet, the network decides most of the time. Newman and Bruno CLI are test runners that load a whole collection, so they do more than send one request. "n/a" means the tool has no comparable mode.

[All results, versions and method](docs/BENCHMARKS.md). [Every single run as CSV](bench/results/2026-12-28/runs.csv). Don't take our word for it: [run it yourself](docs/BENCHMARKS.md#run-it-yourself).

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

## The window

```sh
curlew window                 # an empty request
curlew window users/add       # a saved one
```

It shows its first picture in about 11 ms, uses 11 MB of memory and no CPU while it waits. There is no browser engine in it, and it doesn't need the graphics card.

Type an address and press Enter. After the address you can add the same items as on the command line: Tab adds one, Enter adds it and sends.

| Key | What it does |
|---|---|
| `Ctrl K` | every command |
| `Ctrl P`, `Ctrl S`, `Ctrl N` | open, save, new |
| `Ctrl E`, `Alt M` | environment, method |
| `Ctrl Shift E` | edit the values of the environment |
| `F2` | rename the request |
| `Ctrl Shift A` | save the answer to a file |
| `Ctrl V` | paste a cURL command into the address to read it |
| `Ctrl Shift C` | copy the request as cURL |
| `Ctrl F`, `F3` | find in the answer, next one |
| `Ctrl I`, `Ctrl R` | answer headers, answer as received |
| `Ctrl +`, `Ctrl -` | 200%, 100% |
| `F6`, `Esc` | next part, cancel or back to the address |

The history on the left also lists what your terminal and your agent sent, the moment they send it. When you change a request file in your editor, the window reads it again. The window is new: it needs Linux with X11 or XWayland, and scales in whole steps, 100% or 200%.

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

`tools/check.sh` runs every check: unit tests, lint, build, end-to-end tests and the size budget.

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
| `src/window/` | The window: X11, drawing, text editing, and what keys and clicks do |
| `tests/e2e.py` | The real program against a local server |
| `tests/screen.py` | A pretend display, so the window is tested without a real one |
| `tools/` | All checks, the font baker, the screenshots for the docs |
| `bench/` | Benchmarks, their raw results and charts, and an installer for the other tools |

## The name

A curlew is a wading bird with a long, curved bill. It flies a long way and comes back, like a request, and its name starts with `curl`.

## License

[MIT](LICENSE). The window contains letters drawn from [Inter](tools/fonts/Inter-OFL.txt) and [JetBrains Mono](tools/fonts/JetBrainsMono-OFL.txt), both under the SIL Open Font License 1.1.
