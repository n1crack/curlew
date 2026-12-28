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
- [ ] **2b. Window, finished.** Done: 200% screens, find in the answer, files and history that update by themselves. Environments are edited in the window, long lines wrap, and an answer can be saved to a file. Next: the system's dark or light setting, and drafts that survive a restart.
- [ ] **3. Any server.** TLS 1.2, IPv6, connection reuse, file uploads, streaming answers.
- [ ] **4. Windows.** The same app and command line on Windows 10 and 11.
- [ ] **5. Move in.** Import from Postman, OpenAPI and HAR files.
- [ ] **6. Checks.** Expected status and values in a saved request, and `curlew test` for CI.
- [ ] **7. macOS.**

The order can change with what people need.
