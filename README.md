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

- **Light.** One 2.4 MB file that needs only the C library. No browser engine, runtime or background service.
- **Quick.** It starts in under a millisecond, so it feels like part of the shell.
- **Your requests are text files.** They live in a `.curlew` folder, read well in a diff and go in Git with your code.
- **Ready for AI agents.** A built-in MCP server lets an agent call your API without ever being told your keys.
- **No account.** Nothing is synced, and Curlew sends no usage data.

### Measured

One GET to a server on the same machine, Linux x86-64 under WSL2:

| | Curlew 0.1.0 | curl 8.18 |
|---|---|---|
| Whole command, median of 60 | 1.9 ms | 6.4 ms |
| Peak memory, median of 5 | 3.4 MB | 12.5 MB |

curl does far more than Curlew and loads more libraries to do it. The table shows what one request costs you, not which tool is better.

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
- No file uploads, streaming, WebSockets, GraphQL helpers or proxies yet.
- No desktop window yet. It's next on the [roadmap](docs/ROADMAP.md).

## Development

```sh
blood test
blood lint
```

| File | Contents |
|---|---|
| `src/main.blood` | Command line and terminal output |
| `src/request.blood` | Requests, their file format, variables |
| `src/items.blood` | `key=value` items |
| `src/curl.blood` | cURL import and export |
| `src/send.blood` | Sending and timing |
| `src/store.blood` | Saved requests, environments, history |
| `src/mcp.blood` | MCP server |
| `src/paint.blood` | Colours, sizes, safe terminal text |

## The name

A curlew is a wading bird with a long, curved bill. It flies a long way and comes back, like a request, and its name starts with `curl`.

## License

[MIT](LICENSE)
