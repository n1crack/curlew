<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img src="docs/assets/wordmark-light.svg" alt="Curlew" width="420">
  </picture>
</p>

<p align="center">A small, fast API client for Mac and Linux: a desktop window, a command line<br>and an MCP server for AI agents, in one 4 MB file. Written in <a href="https://github.com/anomalyco/blood">Blood</a>.</p>

<p align="center">
  <a href="https://usecurlew.com">Website</a> ·
  <a href="#install">Install</a> ·
  <a href="#send-a-request">Command line</a> ·
  <a href="#the-window">Window</a> ·
  <a href="#ai-agents-mcp">AI agents</a> ·
  <a href="docs/BENCHMARKS.md">Benchmarks</a> ·
  <a href="docs/ROADMAP.md">Roadmap</a>
</p>

```sh
curl -fsSL https://usecurlew.com/install.sh | sh    # Linux, WSL2 and macOS
```

<img src="docs/assets/demo.gif" width="1200" alt="Curlew's window in use: a saved request is opened and sent, a word is found in its answer, and an address with JSON values is typed and sent.">

> **Early software.** Curlew's TLS comes from Blood's own library, which has had no independent security audit. Don't send production keys through it yet.

## Why Curlew

- **Light.** One 4 MB file for the window, the command line and the MCP server. No browser engine, no runtime, nothing left running in the background.
- **Quick.** The program starts in half a millisecond, the window opens in about 10 ms, and a small request took a quarter of curl's time in [our tests](#benchmarks).
- **Your requests are text files.** They live in a `.curlew` folder, read well in a diff and go in Git with your code.
- **Ready for AI agents.** A built-in MCP server lets an agent call your API [without being told your keys](#ai-agents-mcp).
- **Easy to move in and out.** It reads Postman collections, OpenAPI files and cURL commands, and writes Postman and cURL.
- **No account.** Nothing is synced, and Curlew sends no usage data. The window [looks for a new version](#updates) once a day, which you can turn off.

## Install

```sh
curl -fsSL https://usecurlew.com/install.sh | sh
curlew example.com
```

This puts one file in `~/.local/bin` and, on a desktop, adds Curlew to your applications. On a Mac it's `Curlew.app` in `~/Applications`, with the command linked to it. It checks the download's SHA-256 sum and never uses `sudo`. You can [read the script](docs/install.sh) first, or take the file from the [releases](https://github.com/n1crack/curlew/releases) yourself.

It runs on any **Linux** on x86-64 (2009 or newer) or ARM64, including WSL2, because the program needs no system libraries. HTTPS uses your system's list of trusted certificates (`ca-certificates`).

On a **Mac** it needs an Apple chip and macOS 15 or newer. The window is a real Mac window, with a menu bar and `Cmd` in place of `Ctrl`.

Windows is planned; see the [roadmap](docs/ROADMAP.md).

To remove it, delete what the installer wrote. Your requests in `~/.config/curlew` and in your projects stay.

```sh
# Linux
rm -f ~/.local/bin/curlew ~/.local/share/applications/curlew.desktop
rm -f ~/.local/share/icons/hicolor/scalable/apps/curlew.svg
# macOS
rm -rf ~/.local/bin/curlew ~/Applications/Curlew.app
```

### Updates

`curlew update` gets the newest version. The window asks GitHub once a day which version is the newest, with an ordinary request that says nothing about you, and shows a button when there is one. Nothing is installed until you click it. Turn it off in Settings under "New versions", or with `CURLEW_UPDATES=off`. On a Mac the menu also has "Check for Updates…".

An update runs the same install script, and replaces the program where it is. It needs `curl` or `wget`.

<details>
<summary>Build it yourself</summary>

You need [Blood](https://github.com/anomalyco/blood#get-started) and Clang 16 or newer. The project pins its Blood version, and `blood` downloads it if you don't have it.

```sh
git clone https://github.com/n1crack/curlew.git
cd curlew
blood build curlew.main -o ./curlew
```

`tools/release.sh` builds the static programs of a release, and `tools/mac.sh` the Mac app.

</details>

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

Redirects are followed with `-L`. `--fail` exits with 4 for a 4xx answer and 5 for a 5xx one, which is handy in scripts. `curlew --help` lists every option.

## The window

```sh
curlew window                 # an empty request
curlew window users/add       # a saved one
```

Type an address and press Enter. That's all a request needs; the rest is there when you want it.

- **Edit in parts or as text.** Parameters, headers, authorization and body each have a page. `</>` shows the same request as the text of its file.
- **See what goes out.** Beside the answer, "Request" shows exactly what will be sent, with the variables filled in. Redirects are followed, and each step is listed.
- **Type it all in one line.** After the address you can add the same items as on the command line, like `name=Ada`. Tab adds one, Enter adds it and sends.
- **Tabs.** Each has its own request and answer. Saved requests that were open are back the next time you open the window. When they don't all fit, the number beside them lists them.
- **Folders.** `Ctrl S` saves at once under a name made from the address. Double-click a name to change it, and drag requests and folders into the order you like.
- **Send a whole folder at once.** "Send all" shows a square for each answer, so you see at a glance which one failed.
- **One history.** It also lists what your terminal and your agent sent, the moment they send it.
- **Your editor is welcome.** Change a request's file there, and the window reads it again.

It draws itself on the CPU, without a browser engine, and only what changed. The first picture is there in about 10 ms. While it waits it uses 8 MB of memory and no CPU; on a Mac with a sharp screen it's 45 MB, and 32 MB after ten seconds without work.

| Key | What it does |
|---|---|
| `Ctrl K` | every command |
| `Ctrl P`, `Ctrl S`, `Ctrl N`, `Ctrl W` | open, save, new, close |
| `Ctrl Tab`, `Ctrl Shift T` | next tab, bring back the closed one |
| `Ctrl E`, `Alt M` | environment, method |
| `Ctrl Shift E` | variables and environments |
| `F2` | rename the request |
| `Ctrl H` | history |
| `Ctrl O`, `Ctrl Shift O` | import a Postman or OpenAPI file, export |
| `Ctrl B`, `Alt R` | show or hide the list, the answer |
| `Alt S` | send all requests of the folder |
| `Ctrl Shift A` | save the answer to a file |
| `Ctrl V` | paste a cURL command into the address to read it |
| `Ctrl Shift C` | copy the request as cURL |
| `Ctrl F`, `F3` | find in the answer, next one |
| `Ctrl I`, `Ctrl R` | answer headers, answer as received |
| `Ctrl +`, `Ctrl -` | 200%, 100% (Linux) |
| `Ctrl L` | go to the address |
| `F6`, `Esc` | next part, cancel or close |

On a Mac, `Ctrl` is `Cmd` and `Alt` is `Option`; only `Ctrl Tab` stays the same.

## Save requests

```sh
curlew POST '{{host}}/users' name=Ada --save users/add
curlew run users/add --env dev
curlew run users/                 # the whole folder at once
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

## From Postman and OpenAPI

```sh
curlew import shop.postman_collection.json
curlew import openapi.json
curlew export users > users.postman_collection.json
```

The requests go into a folder of their own and their variables into an environment. Curlew names what it had to leave out, such as file uploads. OpenAPI files have to be JSON; YAML isn't read yet.

## From and to cURL

```sh
curlew import users/list "curl 'https://api.example.com/users' -H 'Accept: application/json'"
curlew run users/list --curl
```

An option Curlew can't honour, such as a file upload, is an error instead of a request that quietly does something else. `--curl` fills in variables, so its output can contain your keys.

## AI agents (MCP)

Curlew speaks the [Model Context Protocol](https://modelcontextprotocol.io). To add it to Claude Code:

```sh
claude mcp add curlew -- curlew mcp --env dev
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
| **Curlew** | **1.5 ms** | **1.5 ms** | **16.3 ms** | **102 ms** | **3.7 MB** | **4.5 MB** |
| wget | 3.2 ms | 3.2 ms | 20.7 ms | n/a | 4.8 MB | 4.9 MB |
| curl | 6.0 ms | 5.9 ms | 18.6 ms | n/a | 10.8 MB | 10.9 MB |
| xh | 7.8 ms | 7.8 ms | 62.2 ms | 778 ms | 6.7 MB | 57.4 MB |
| curlie | 8.7 ms | 8.6 ms | 21.3 ms | 115 ms | 10.9 MB | 10.8 MB |
| Restish | 29.4 ms | 28.2 ms | 787 ms | 8,092 ms | 27.8 MB | 585 MB |
| HTTPie | 264 ms | 268 ms | 277 ms | 1,241 ms | 38.9 MB | 39.0 MB |
| Newman (Postman) | 754 ms | 761 ms | n/a | n/a | 148 MB | n/a |
| Bruno CLI | 1,339 ms | 1,348 ms | n/a | n/a | 232 MB | n/a |

- **A small GET takes 1.5 ms**, start to finish: about 4 times faster than curl, 170 times faster than HTTPie and 500 times faster than Newman.
- **A 50 MB download needs 4.5 MB of memory**, because Curlew passes the data on as it arrives. Its time is close to curl's and wget's; on one of three machines they were level.
- **1 MB of JSON is formatted and coloured in 0.1 seconds**, a little faster than curlie; HTTPie takes 1.2 seconds.
- **The MCP server sits at 4 MB** and answers a tool call, request included, in 0.4 ms.

These are medians of version 0.3.0 on one of GitHub's Linux x86-64 machines, against a server on the same machine. Over the internet, the network decides most of the time. Newman and Bruno CLI are test runners that load a whole collection, so they do more than send one request. "n/a" means the tool has no comparable mode.

[All results, versions and method](docs/BENCHMARKS.md). [Every single run as CSV](bench/results/2026-12-29/runs.csv). Don't take our word for it: [run it yourself](docs/BENCHMARKS.md#run-it-yourself).

## What it stores

`~/.local/state/curlew/history.jsonl` holds the time, method, address, status, duration and size of each request. The query string, user name, headers and bodies are left out. A file named `window` beside it holds the window's settings and the names of the open tabs.

## Known limits

- HTTPS needs a server with TLS 1.3. Servers that stop at TLS 1.2 fail with a handshake error.
- HTTP/1.1 over IPv4 only, with a new connection for each request.
- Answers shown in a terminal or read with `--include` or `--follow` are held in memory, up to 64 MB. Piped ones are streamed.
- No file uploads, live streams, WebSockets, GraphQL helpers or proxies yet.
- No way to accept a self-signed certificate yet.
- On Linux the window needs X11 or XWayland, and scales in whole steps: 100% or 200%. Everywhere it draws Latin, Greek and Cyrillic letters only.

## Feedback

Something broken, or missing before you could use Curlew for a day? [Open an issue](https://github.com/n1crack/curlew/issues). `curlew --version` and the name of your system help.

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
| `src/batch.blood` | Whole folders at once |
| `src/curl.blood` | cURL import and export |
| `src/exchange.blood`, `src/openapi.blood` | Postman collections in and out, OpenAPI in |
| `src/send.blood` | Sending and timing |
| `src/store.blood` | Saved requests, environments, history |
| `src/mcp.blood` | MCP server |
| `src/update.blood` | New versions |
| `src/paint.blood` | Colours, sizes, safe terminal text |
| `src/window/` | The window: X11, drawing, text editing, and what keys and clicks do |
| `src/mac/` | The Mac's own window, menus and file dialogs |
| `tests/e2e.py` | The real program against a local server |
| `tests/mac.py` | The real window on a real Mac |
| `tests/screen.py` | A pretend display, so the window is tested without a real one |
| `tools/` | All checks, the release build, the font baker, the pictures for the docs |
| `bench/` | Benchmarks, their raw results and charts, and an installer for the other tools |

## License

[MIT](LICENSE). The window contains letters drawn from [Inter](tools/fonts/Inter-OFL.txt) and [JetBrains Mono](tools/fonts/JetBrainsMono-OFL.txt), both under the SIL Open Font License 1.1.
