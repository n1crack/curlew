# Roadmap

Curlew grows in short sprints. Each one ends with something you can use, and has to stay inside the budget.

## Budget

| | Limit |
|---|---|
| Command line, peak memory for a small request | 8 MB |
| Desktop window, memory when idle | 40 MB |
| Desktop window, CPU when idle | 0% |
| Program size | 6 MB |
| GPU | not needed |

## Sprints

- [x] **1. Core.** Requests, saved files, environments, history, cURL import and export, MCP server.
- [x] **2. Window.** A desktop app for Linux with its own lightweight drawing: address bar, request editor, coloured answer, saved requests, history. It redraws only what changed.
- [x] **2b. Window, finished.** Tabs, folders, tables for parameters and headers, authorization, history, variables, whole folders sent at once, redirects step by step. It follows the system's dark or light setting, and requests that weren't saved survive a restart.
- [x] **3. Any server.** TLS 1.2, self-signed certificates, IPv6, connection reuse, file uploads, answers that arrive live.
- [x] **4. Windows.** The same app and command line on Windows 10 and 11, with the system's own window, menus and file dialogs. Text fits screens at 125% and 150% too.
- [x] **5. Move in.** Postman collections in and out, OpenAPI in JSON and YAML, HAR recordings, cURL.
- [x] **6. Checks.** Expected status and values in a saved request, and `curlew test` for CI.
- [x] **7. macOS.** A real Mac window, on Apple chips with macOS 15 or newer.
- [x] **8. More than JSON.** WebSocket, GraphQL, proxies and HTTP/2; web pages as Markdown, links or picked data.
- [x] **9. Linked requests.** Scripts in JavaScript, with the usual names of Postman: sign in first when the token is over, keep a value from an answer, check it, sign a request.
- [x] **10. Cookies.** Kept and sent as in a browser, with a page to see and remove them.
- [x] **11. Data from JSON.** `--pick` and the window take the parts you name out of JSON too.
- [x] **12. OAuth 2.** In the browser, with a code, for programs and with a password. Tokens are renewed by themselves.
- [x] **13. Copy as code.** JavaScript, Python, Go and PHP.
- [x] **14. Compare and repeat.** What changed between two answers, and how fast one request is over many tries.

## Later

- **A signed program** for Windows. That needs a paid certificate, so for now Windows may ask once whether you trust Curlew. The Mac app is signed and checked by Apple.

The order can change with what people need.
