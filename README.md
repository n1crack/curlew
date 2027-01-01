<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img src="docs/assets/wordmark-light.svg" alt="Curlew" width="420">
  </picture>
</p>

<p align="center">A small, fast API client for Mac, Linux and Windows: a desktop window, a command line<br>and an MCP server for AI agents, in one 6 MB file. Written in <a href="https://github.com/anomalyco/blood">Blood</a>.</p>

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
irm https://usecurlew.com/install.ps1 | iex         # Windows, in PowerShell
```

<img src="docs/assets/demo.gif" width="1200" alt="Curlew's window in use: a saved request is opened and sent, a word is found in its answer, and an address with JSON values is typed and sent.">

> **Early software.** Curlew's TLS 1.3 comes from Blood's own library, and its TLS 1.2 is part of Curlew. Neither has had an independent security audit. Don't send production keys through it yet.

## Why Curlew

- **Light.** One 6 MB file for the window, the command line and the MCP server. No browser engine, no runtime, nothing left running in the background.
- **Quick.** The program starts in half a millisecond, the window opens in about 10 ms, and a small request took a quarter of curl's time in [our tests](#benchmarks).
- **More than JSON.** WebSocket, GraphQL, live events, HTTP/2 and proxies work in the window and in the terminal.
- **Answers as data.** [Pull just the parts you want](#data-from-json-and-web-pages) out of JSON or a web page, or read the page as Markdown.
- **Scripts in JavaScript.** Sign in first, keep a token, [check an answer](#link-requests-with-a-script). Scripts from Postman work, too.
- **Your requests are text files.** They live in a `.curlew` folder, read well in a diff and go in Git with your code.
- **Ready for AI agents.** A built-in MCP server lets an agent call your API [without being told your keys](#ai-agents-mcp).
- **Easy to move in and out.** It reads Postman collections, OpenAPI files, HAR recordings and cURL commands, and writes Postman and cURL.
- **No account.** Nothing is synced, and Curlew sends no usage data. The window [looks for a new version](#updates) once a day, which you can turn off.

## Install

On Linux, WSL2 and a Mac:

```sh
curl -fsSL https://usecurlew.com/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://usecurlew.com/install.ps1 | iex
```

Then try `curlew example.com`.

On Linux and a Mac this puts one file in `~/.local/bin` and, on a desktop, adds Curlew to your applications. On a Mac it's `Curlew.app` in `~/Applications`, with the command linked to it. It checks the download's SHA-256 sum and never uses `sudo`. You can read the script first ([Linux and Mac](docs/install.sh), [Windows](docs/install.ps1)), or take the file from the [releases](https://github.com/n1crack/curlew/releases) yourself.

It runs on any **Linux** on x86-64 (2009 or newer) or ARM64, including WSL2, because the program needs no system libraries. HTTPS uses your system's list of trusted certificates (`ca-certificates`).

On a **Mac** it needs an Apple chip and macOS 15 or newer. The window is a real Mac window, with a menu bar and `Cmd` in place of `Ctrl`.

On **Windows** it needs a 64-bit Windows 10 or 11. The installer puts Curlew in `%LOCALAPPDATA%\Programs\Curlew`, on your `PATH` and in the Start menu, without an administrator. The program isn't signed yet, so if you download the zip with a browser, SmartScreen may ask before the first start.

To remove it, delete what the installer wrote. Your requests in `~/.config/curlew` (`%APPDATA%\curlew` on Windows) and in your projects stay.

```sh
# Linux
rm -f ~/.local/bin/curlew ~/.local/share/applications/curlew.desktop
rm -f ~/.local/share/icons/hicolor/scalable/apps/curlew.svg
# macOS
rm -rf ~/.local/bin/curlew ~/Applications/Curlew.app
```

```powershell
# Windows; then take the folder out of your PATH under "Edit environment variables for your account"
Remove-Item -Recurse "$env:LOCALAPPDATA\Programs\Curlew", "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Curlew.lnk"
```

### Updates

`curlew update` gets the newest version. The window asks GitHub once a day which version is the newest, with an ordinary request that says nothing about you, and shows a button when there is one. Nothing is installed until you click it. Then one more click restarts Curlew, with your tabs as they were. Turn it off in Settings under "New versions", or with `CURLEW_UPDATES=off`. On a Mac the menu also has "Check for Updates…".

An update runs the same install script, and replaces the program where it is. It needs `curl` or `wget`, and on Windows only PowerShell, which is part of it.

<details>
<summary>Build it yourself</summary>

You need [Blood](https://github.com/anomalyco/blood#get-started) and Clang 16 or newer. The project pins its Blood version, and `blood` downloads it if you don't have it.

```sh
git clone https://github.com/n1crack/curlew.git
cd curlew
blood build curlew.main -o ./curlew
```

`tools/release.sh` builds the programs of a release for Linux and Windows, both on Linux, and `tools/mac.sh` the Mac app.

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
curlew :3000/photos title=Me file@me.png       # a form with a file
```

| Write | To send |
|---|---|
| `Name:value` | a header |
| `key=text` | a JSON string, or a form field with `-f` |
| `key:=json` | a JSON number, boolean, list or object |
| `key==value` | a query parameter |
| `key@path` | a file, with the other items as fields of the same form |

In a terminal you see the status, time, size, headers and a coloured body. In a pipe you get the body alone, byte for byte:

```sh
curlew api.github.com/repos/n1crack/curlew | jq .full_name
```

Server-sent events show up as they arrive, for as long as the server sends them. `Ctrl C` stops.

A server of your own may have a certificate that nobody signed. `-k` takes any certificate, for that one request.

Cookies that a server sets go along the next time, as in a browser. `curlew cookies` lists them without their values, `--clear` forgets them, and `--no-cookies` leaves them out of one request.

Redirects are followed with `-L`. `--fail` exits with 4 for a 4xx answer and 5 for a 5xx one, which is handy in scripts. `curlew --help` lists every option.

### Compare, repeat, copy as code

```sh
curlew diff users@dev users@prod              # one saved request in two environments
curlew diff :3000/users :4000/users           # or any two addresses
curlew :3000/users --repeat 200 --at-once 8   # how fast, and how evenly
curlew run users/add --code python            # also js, go and php
```

`diff` puts the names in JSON in order first, so only values count. It exits with 1 when something is different. `--repeat` shows the fastest, the slowest, what half, 90% and 99% of the answers stay under, and a bar for every step between.

### Data from JSON and web pages

```sh
curlew example.com -m                                  # readable Markdown
curlew example.com --links                             # every link, once, with its full address
curlew shop.test --pick 'article.card>(h2+.price+a@href)'
```

`--pick` pulls data out of a page or of JSON, in the shorthand that Emmet and CSS share. The last line prints one row for every card, with tabs between the parts, ready for a spreadsheet:

```
Lamp	10	https://shop.test/lamp
Table	20	https://shop.test/table
```

| Write | To get |
|---|---|
| `ul.menu>li` | the text of each `li` right inside `ul.menu`; a space instead of `>` is anywhere below |
| `a.title@href` | an attribute |
| `h2+p` | the `p` right after an `h2` |
| `a[href^=https]` | also `[name]`, `[name=value]`, `*=` and `$=` |
| `li{Sale}*5` | the first five that contain this text |
| `article>(h2+.price)` | a row for each `article`, with the first match for each part |

In JSON the names of fields stand where tags would:

```sh
curlew :3000/orders --pick 'items>name'                     # every name, one per line
curlew :3000/orders --pick 'items>(id+name+owner.login)'    # a row for each item
curlew :3000/orders --pick 'items[state=open]>id'           # only the open ones
curlew :3000/orders --pick 'items>length'                   # how many
```

Lists on the way are looked through, `items>0` is the first one, and a name alone is found anywhere.

It reads the HTML as the server sent it and doesn't run a page's scripts. A saved request keeps its `--pick`, as the line `# Pick: ul.menu>li`.

### WebSocket and GraphQL

```sh
curlew wss://echo.example.com                          # each line you type is a message
curlew api.example.com/graphql -g 'query($id: ID!) { user(id: $id) { name } }' id=7
curlew schema api.example.com/graphql                  # what the server has
```

### Proxies and HTTP/2

`-x http://proxy:3128` or `-x socks5://proxy:1080` goes through a proxy, with `user:password@` if it needs one. Without it, Curlew uses `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY` and `NO_PROXY`. `--http2` asks for HTTP/2, and falls back to HTTP/1.1 when the server doesn't have it.

## The window

```sh
curlew window                 # an empty request
curlew window users/add       # a saved one
```

Type an address and press Enter. That's all a request needs; the rest is there when you want it.

- **Edit in parts or as text.** Parameters, headers, authorization and body each have a page. The two icons at the top right switch between those and the same request as the text of its file.
- **See what goes out.** Beside the answer, "Request" shows exactly what will be sent, with the variables filled in. Redirects are followed, and each step is listed.
- **Type it all in one line.** After the address you can add the same items as on the command line, like `name=Ada`. Tab adds one, Enter adds it and sends.
- **Tabs.** Each has its own request and answer. What was open is back the next time you open the window, also what you hadn't saved. One click in the list shows a request in a slanted tab that the next click takes over; a double click, a change or sending keeps it open.
- **Folders.** `Ctrl S` saves at once under a name made from the address. `F2` or a right-click changes a name. Drag requests and folders into the order you like.
- **Send a whole folder at once.** "Send all" shows how each answer was, so you see at a glance which one failed. A script that ends with `return response.json().id === 7` decides itself what counts as good.
- **One history.** It also lists what your terminal and your agent sent, the moment they send it.
- **Live answers.** Server-sent events appear one by one. `Esc` stops them and keeps what came.
- **Answers as you need them.** The name over an answer opens a list: a web page as Markdown, its links or its HTML, JSON as received, or only the data you pick. `Alt X` picks.
- **What changed?** `Alt B` shows what is different from the last answer of the same request. Put an answer aside, and you can compare any other with it.
- **How fast?** "Repeat this request" sends it 20, 100 or 500 times and draws how long the answers took.
- **You keep your place.** History, variables, cookies and settings open over the tab you're in. `Esc` or "Back" brings you back to it.
- **Scripts in JavaScript.** The Script part has a box for what runs before the request and one for what runs on its answer, with suggestions from the last answer.
- **Comments in JSON.** `// like this` or `/* this */`. They are saved with the request and left out when it's sent. `Ctrl /` turns lines into comments and back.
- **Variables where you need them.** Select a part of an address, a header or a body, right-click, and turn it into a variable of the environment you choose.
- **Sign in with OAuth 2.** The Auth part has a button for it, and says how long the token lasts.
- **WebSocket.** Type a `wss://` address and connect. What you send and what comes stand in one list.
- **Dark or light.** It follows your system, or stays as you like it.
- **Your editor is welcome.** Change a request's file there, and the window reads it again.

It draws itself on the CPU, without a browser engine, and only what changed. The first picture is there in about 10 ms. While it waits it uses less than 10 MB of memory and no CPU; on a Mac with a sharp screen it's 45 MB, and 32 MB after ten seconds without work. On Windows it's 14 MB, and the first picture takes about 100 ms, a third of which Windows needs to start any program.

| Key | What it does |
|---|---|
| `Ctrl K` | every command |
| `Ctrl P`, `Ctrl S`, `Ctrl N`, `Ctrl W` | open, save, new, close |
| `Ctrl Tab`, `Ctrl Shift T` | next tab, bring back the closed one |
| `Ctrl E`, `Alt M` | environment, method |
| `Ctrl Shift E` | variables and environments |
| `F2` | rename the request |
| `Ctrl H` | history |
| `Ctrl O`, `Ctrl Shift O` | import a Postman, OpenAPI or HAR file, export |
| `Ctrl B`, `Alt R` | show or hide the list, the answer |
| `Alt S` | send all requests of the folder |
| `Ctrl Shift A` | save the answer to a file |
| `Ctrl V` | paste a cURL command into the address to read it |
| `Ctrl Shift C` | copy the request as cURL |
| `Ctrl F`, `F3` | find in the answer, next one |
| `Ctrl I`, `Ctrl R` | answer headers, answer as received |
| `Ctrl Shift R` | web page as Markdown |
| `Alt X`, `Alt B` | pick data from the answer, see what changed in it |
| `Alt K`, `Alt O` | script of the request, cookies |
| `Ctrl +`, `Ctrl -`, `Ctrl 0` | larger, smaller, as the screen has it (Linux and Windows) |
| `Ctrl L` | go to the address |
| `F6`, `Esc` | next part, cancel or close |

On a Mac, `Ctrl` is `Cmd` and `Alt` is `Cmd Option`; only `Ctrl Tab` stays the same.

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

### Link requests with a script

Scripts are JavaScript. `# Before:` runs before the request, `# After:` on its answer. In the window each has a box; in the file every line starts with the word:

```
GET {{host}}/me
Authorization: Bearer {{token}}
# Before: if (expired(env.token)) await run("login")
# After: const user = response.json()
# After: env.name = user.name
# After: test("is fine", () => response.status === 200)
# After: console.log("Hello", user.name)
```

`run("login")` sends the saved request `login` first, and its own script can say `env.token = response.json().access_token`. A value that a script puts into `env` is kept for the next time, in the secret file of your environment.

| Write | To |
|---|---|
| `env.name = value` | keep a value for `{{name}}`; `env.name` reads it, `delete env.name` empties it |
| `response.json()`, `.status`, `.time`, `.headers.get("etag")` | look at the answer |
| `await run("login")` | send a saved request and get its answer; it fails from status 400 on |
| `request.headers.set("X-Sign", hmac(env.key, request.body))` | send a header that has to be worked out; `request.url`, `.body` and `.method` can be changed, too |
| `test("name", () => ...)` | check something; `curlew test` counts it. `expect(x).toBe(1)` and `expect(x).to.equal(1)` both work in it |
| `console.log(value)` | show it |

There are `expired(token)`, `jwt(token)`, `uuid()`, `random(1, 6)`, `base64()`, `sha256()`, `md5()` and `hmac(key, text)`. The window lists them as you type, together with what is in the last answer, and tells you the line of a mistake. **[More examples](docs/SCRIPTS.md)**

**From Postman?** `pm.environment`, `pm.response`, `pm.test`, `pm.expect` and `pm.request` work, and the scripts of a request come along when you import a collection.

[QuickJS](https://bellard.org/quickjs/) runs the scripts. They can't read files, start programs or open connections of their own, and one that works for more than 5 seconds is stopped.

### Sign in with OAuth 2

```
GET https://api.example.com/me
# OAuth: browser
# OAuth-Server: https://login.example.com
# OAuth-Client: {{client_id}}
# OAuth-Scope: openid profile
```

```sh
curlew login me        # opens your browser once
curlew run me          # from now on the token is there, and is renewed by itself
curlew logout me
```

| `# OAuth:` | For |
|---|---|
| `browser` | a person who signs in, with PKCE |
| `device` | a machine without a browser: you enter a short code on your phone |
| `client` | a program with an ID and a secret; nobody has to sign in |
| `password` | older services |

Curlew asks the server where to sign in. If it doesn't say, name the addresses with `# OAuth-Authorize`, `# OAuth-Token` and `# OAuth-Device`. The service has to know the address that the browser comes back to: `http://127.0.0.1:8912/callback`, or your own in `# OAuth-Callback`. Requests with the same settings share one token.

### Send files

```
POST {{host}}/photos
Content-Type: multipart/form-data

title=Me&file=@img/me.png
```

A value that starts with `@` is a file; write `%40` for text that starts with one. When a file is the whole body, leave the body empty and name the file in a comment: `# Body-File: backup.zip`. Paths start at the folder that has `.curlew` in it. A file can have up to 512 MB, and is held in memory while it's sent.

A comment is also how a request for a server of your own takes any certificate: `# Certificate: any`. In the window, `Ctrl K` has a command for it.

## Check the answers

Write in a saved request what you expect of its answer:

```
POST {{host}}/users
# Expect-Status: 201
# Expect-Header: Content-Type contains json
# Expect-Body: name == Ada
# Expect-Body: roles.0 exists
# Expect-Time: 500 ms
Content-Type: application/json

{"name":"Ada"}
```

```sh
curlew test                               # every saved request
curlew test users/ --junit report.xml     # a folder, with a report for your CI server
```

It prints what was different and exits with 1 if anything was. A request without expectations passes with any answer below 400. A status can be `2xx` or a list like `200, 404`. Headers and values in a JSON body can be compared with `==`, `!=`, `<`, `>`, `<=`, `>=`, `contains`, `exists` and `missing`, and `.length` counts a list. `# Expect-Body: contains text` looks at the whole body.

For anything else there is a script: `# After: return response.json().items.length > 3`. `false` counts as failed.

## From Postman and OpenAPI

```sh
curlew import shop.postman_collection.json
curlew import openapi.yaml            # or JSON
curlew import recording.har           # what a browser recorded
curlew export users > users.postman_collection.json
```

The requests go into a folder of their own and their variables into an environment. Scripts of requests come along; those of folders and whole collections are named as left out. Keys and cookies in a recording become variables, so they don't end up in your Git history.

## From and to cURL

```sh
curlew import users/list "curl 'https://api.example.com/users' -H 'Accept: application/json'"
curlew run users/list --curl
```

An option Curlew can't honour is an error instead of a request that quietly does something else. `--curl` fills in variables, so its output can contain your keys.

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
- An agent can run a saved request that sends files, but can't write one, or name a file itself. It can't turn off the check of a certificate either.
- An agent's saved requests use your OAuth token, but it can't sign in for you or see the token. `send_request` neither sends nor keeps cookies.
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
| **Curlew** | **1.0 ms** | **1.4 ms** | **20.0 ms** | **96.0 ms** | **4.4 MB** | **4.7 MB** |
| wget | 2.7 ms | 2.7 ms | 19.6 ms | n/a | 4.9 MB | 4.9 MB |
| curl | 5.3 ms | 5.4 ms | 18.3 ms | n/a | 10.9 MB | 11.0 MB |
| xh | 7.4 ms | 7.5 ms | 57.5 ms | 778 ms | 6.7 MB | 57.2 MB |
| curlie | 7.8 ms | 7.8 ms | 19.7 ms | 113 ms | 11.0 MB | 10.9 MB |
| Restish | 28.0 ms | 27.1 ms | 892 ms | 8,071 ms | 27.6 MB | 586 MB |
| HTTPie | 256 ms | 250 ms | 269 ms | 1,279 ms | 38.8 MB | 39.0 MB |
| Newman (Postman) | 741 ms | 749 ms | n/a | n/a | 148 MB | n/a |
| Bruno CLI | 1,315 ms | 1,313 ms | n/a | n/a | 227 MB | n/a |

- **A small GET takes 1 ms**, start to finish: about 5 times faster than curl, almost 250 times faster than HTTPie and 700 times faster than Newman.
- **A 50 MB download needs 4.7 MB of memory**, because Curlew passes the data on as it arrives. Its time is close to curl's and wget's: in the two newest runs a little behind them, in earlier ones ahead.
- **1 MB of JSON is formatted and coloured in 0.1 seconds**, a little faster than curlie; HTTPie takes 1.3 seconds.
- **The MCP server sits at 4.5 MB** and answers a tool call, request included, in 0.44 ms.

These are medians of version 0.7.1 on one of GitHub's Linux x86-64 machines, against a server on the same machine. Over the internet, the network decides most of the time. Newman and Bruno CLI are test runners that load a whole collection, so they do more than send one request. "n/a" means the tool has no comparable mode.

[All results, versions and method](docs/BENCHMARKS.md). [Every single run as CSV](bench/results/2027-01-01-0.7.1/runs.csv). Don't take our word for it: [run it yourself](docs/BENCHMARKS.md#run-it-yourself).

## What it stores

`~/.local/state/curlew/history.jsonl` (`%LOCALAPPDATA%\curlew` on Windows) holds the time, method, address, status, duration and size of each request. The query string, user name, headers and bodies are left out. A file named `window` beside it holds the window's settings and the names of the open tabs. `drafts` holds the requests you haven't saved, whole, with any key you typed into them; on Linux and a Mac only you can read it. It goes away when you save or discard them. `cookies` and `tokens` hold what servers gave you to stay signed in, and `values.env` what scripts found without an environment; only you can read those too.

## Known limits

- HTTPS works with TLS 1.3 and with the safe part of TLS 1.2: ECDHE with AES-GCM or ChaCha20. Older versions and ciphers are refused. `-k` always uses TLS 1.2.
- For cookies, Curlew knows only the common shared endings such as `co.uk`, not the whole public list.
- HTTP/2 is only used when you ask for it. There is no HTTP/3. Requests in a folder and in the window share connections, except over TLS 1.2.
- Answers shown in a terminal or read with `--include` or `--follow` are held in memory, up to 64 MB. Piped ones are streamed.
- A proxy that itself is reached over HTTPS isn't supported.
- On Linux the window needs X11 or XWayland. It draws Latin, Greek and Cyrillic letters only.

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
| `src/batch.blood` | Whole folders at once, `curlew test` and its report |
| `src/checks.blood` | What a request expects of its answer |
| `src/script.blood`, `src/js`, `src/flow.blood`, `src/turns.blood` | Scripts with QuickJS, requests that run others first, and which of a folder wait for another |
| `src/oauth.blood`, `src/cookies.blood` | OAuth 2, cookies |
| `src/compare.blood`, `src/repeat.blood` | `curlew diff`, `--repeat` |
| `src/upload.blood` | Files in a request |
| `src/curl.blood` | cURL import and export, requests as code |
| `src/exchange.blood`, `src/openapi.blood`, `src/other.blood` | Postman collections in and out; OpenAPI, YAML and HAR in |
| `src/send.blood` | Sending and timing |
| `src/ws.blood`, `src/graphql.blood`, `src/proxy.blood` | WebSocket, GraphQL, proxies |
| `src/readable.blood`, `src/pick.blood` | Web pages as Markdown and links; `--pick` |
| `src/tls12.blood`, `src/secure.blood` | TLS 1.2, and when it's used |
| `src/store.blood` | Saved requests, environments, history |
| `src/mcp.blood` | MCP server |
| `src/update.blood` | New versions |
| `src/paint.blood` | Colours, sizes, safe terminal text |
| `src/win/` | The Windows window, menus and file dialogs, the Start menu's launcher |
| `src/window/` | The window: X11, drawing, text editing, and what keys and clicks do |
| `src/mac/` | The Mac's own window, menus and file dialogs |
| `tests/e2e.py` | The real program against a local server |
| `tests/https.py` | HTTPS with good, bad and lying servers |
| `tests/mac.py` | The real window on a real Mac |
| `tests/win.py` | The real window on a real Windows |
| `tests/screen.py` | A pretend display, so the window is tested without a real one |
| `tools/` | All checks, the release build, the font baker, the pictures for the docs |
| `bench/` | Benchmarks, their raw results and charts, and an installer for the other tools |

## License

[MIT](LICENSE). The window contains letters drawn from [Inter](tools/fonts/Inter-OFL.txt) and [JetBrains Mono](tools/fonts/JetBrainsMono-OFL.txt), both under the SIL Open Font License 1.1.
