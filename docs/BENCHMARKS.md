# Benchmarks

Measured on 28 December 2026 with [`bench/run.py`](../bench/run.py). The raw numbers are in [`bench/results`](../bench/results).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **3.5 ms** | **4.0 MB** | 2.5 ms | 60 |
| wget | 5.7 ms | 6.0 MB | 4.6 ms | 60 |
| curl | 8.9 ms | 12.5 MB | 7.7 ms | 60 |
| xh | 11.3 ms | 6.7 MB | 9.8 ms | 60 |
| curlie | 12.4 ms | 12.5 MB | 13.0 ms | 60 |
| Restish | 44.4 ms | 27.9 MB | 57.6 ms | 60 |
| HTTPie | 302 ms | 43.2 MB | 301 ms | 10 |
| Newman (Postman) | 778 ms | 150 MB | 914 ms | 7 |
| Bruno CLI | 1,460 ms | 248 MB | 2,069 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.9 ms** | **4.1 MB** | 1.4 ms | 60 |
| wget | 3.2 ms | 6.1 MB | 2.5 ms | 60 |
| curl | 5.8 ms | 12.6 MB | 5.0 ms | 60 |
| xh | 6.9 ms | 6.6 MB | 6.0 ms | 60 |
| curlie | 7.7 ms | 12.5 MB | 7.6 ms | 60 |
| Restish | 27.5 ms | 28.0 MB | 35.3 ms | 60 |
| HTTPie | 234 ms | 43.4 MB | 233 ms | 13 |
| Newman (Postman) | 655 ms | 149 MB | 762 ms | 7 |
| Bruno CLI | 1,129 ms | 248 MB | 1,595 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.1 ms** | **2.8 MB** | 0.8 ms | 60 |
| xh | 2.0 ms | 3.9 MB | 1.7 ms | 60 |
| curlie | 2.3 ms | 2.7 MB | 2.1 ms | 60 |
| wget | 3.4 ms | 5.8 MB | 3.2 ms | 60 |
| curl | 7.4 ms | 13.1 MB | 7.2 ms | 60 |
| Restish | 32.6 ms | 26.3 MB | 44.3 ms | 60 |
| HTTPie | 350 ms | 42.8 MB | 350 ms | 9 |
| Newman (Postman) | 783 ms | 127 MB | 914 ms | 7 |
| Bruno CLI | 1,748 ms | 236 MB | 2,273 ms | 7 |

### GET, 50 MB to a pipe

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **17.7 ms** | **4.5 MB** | 14.4 ms | 9 |
| wget | 20.0 ms | 6.0 MB | 12.4 ms | 9 |
| curl | 22.1 ms | 12.7 MB | 16.4 ms | 9 |
| curlie | 23.3 ms | 12.6 MB | 19.0 ms | 9 |
| xh | 67.7 ms | 57.2 MB | 90.9 ms | 9 |
| HTTPie | 285 ms | 43.7 MB | 281 ms | 9 |
| Restish | 703 ms | 608 MB | 972 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **49.8 ms** | **13.2 MB** | 48.4 ms | 15 |
| curlie | 59.3 ms | 12.6 MB | 64.7 ms | 15 |
| xh | 563 ms | 10.3 MB | 563 ms | 7 |
| HTTPie | 768 ms | 67.3 MB | 761 ms | 7 |
| Restish | 4,327 ms | 62.6 MB | 4,836 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## Curlew's MCP server

After 200 `send_request` calls it held 3.9 MB. The median call, including the HTTP request, took 0.51 ms.

## What you download

| | Size | What it is |
|---|---:|---|
| **Curlew** | **2.7 MB** | the program |
| curlie 1.8.2 | 2.5 MB | the program; it runs curl |
| xh 0.26.3 | 11 MB | the program |
| HTTPie 3.2.4 | 22 MB | Python packages; Python not included |
| Restish 2.3.0 | 34 MB | the program |
| HTTPie Desktop 2025.2.0 | 104 MB | Linux AppImage |
| Bruno 4.4.0 | 175 MB | Linux AppImage |
| Insomnia 13.5.0 | 677 MB | Linux AppImage |

The last three are desktop apps and Curlew doesn't have a window yet, so read their sizes as background, not as a race.

## Method

- **Machine:** Intel Core i5-12600HX, Linux 6.18 under WSL2 on Windows. Every program ran from the Linux disk.
- **Versions:** Curlew 0.1.0, curl 8.18.0, wget 1.25.0, xh 0.26.3, curlie 1.8.2, HTTPie 3.2.4, Restish 2.3.0, Newman 6.2.3, Bruno CLI 4.4.0.
- **Server:** a small Python server inside the script, on the same machine, over plain HTTP. Its own time is part of every result and the same for all.
- **Time:** from starting the program to its exit, median. The tools take turns, so a busy moment hits all of them. The first round is thrown away.
- **Runs:** up to 60 for small requests, 9 for the download and 15 for the coloured JSON. A tool that has used 3 seconds in one test stops after at least 7 runs.
- **Memory:** the highest resident memory `/usr/bin/time` reports, median of 3 or 5 runs. Shared system libraries count, which weighs on curl and curlie.
- **Defaults:** each tool ran with its normal settings. A tuned setup may be faster.

## What this doesn't show

- The machine was in normal use, so expect the numbers to move. In a separate earlier run, Curlew and curl were level on the 50 MB download.
- Real servers are far away. Over the internet, a few milliseconds of start-up rarely matter, except in scripts that send many requests.
- HTTPS, connection reuse and HTTP/2 weren't measured. curl supports reuse and HTTP/2; Curlew doesn't yet.
- Hurl is missing: its release needs a system library that this Linux version no longer has.
