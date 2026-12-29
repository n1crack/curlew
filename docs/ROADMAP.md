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
- [x] **2b. Window, finished.** Tabs, folders, tables for parameters and headers, authorization, history, variables, whole folders sent at once, redirects step by step. Still to come: the system's dark or light setting, and drafts that survive a restart.
- [ ] **3. Any server.** TLS 1.2, IPv6, connection reuse, file uploads, streaming answers.
- [x] **4. Windows.** The same app and command line on Windows 10 and 11, with the system's own window, menus and file dialogs. Still to come: text that fits a screen at 125% or 150%, and a signed program.
- [ ] **5. Move in.** Done: Postman collections in and out, OpenAPI in JSON. Next: OpenAPI in YAML, and HAR files.
- [ ] **6. Checks.** Expected status and values in a saved request, and `curlew test` for CI.
- [x] **7. macOS.** A real Mac window, on Apple chips with macOS 15 or newer.

The order can change with what people need.
