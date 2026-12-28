# Benchmarks

Measured on 28 December 2026 with [`bench/run.py`](../bench/run.py). The numbers are also in [`bench/results`](../bench/results).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **2.0 ms** | **4.5 MB** | 1.4 ms | 60 |
| wget | 3.2 ms | 6.1 MB | 2.5 ms | 60 |
| curl | 6.0 ms | 12.5 MB | 5.2 ms | 60 |
| xh | 6.9 ms | 6.7 MB | 6.0 ms | 60 |
| curlie | 7.7 ms | 12.5 MB | 7.8 ms | 60 |
| Restish | 28.5 ms | 27.8 MB | 36.3 ms | 60 |
| HTTPie | 234 ms | 43.3 MB | 233 ms | 13 |
| Newman (Postman) | 637 ms | 150 MB | 737 ms | 7 |
| Bruno CLI | 1,050 ms | 248 MB | 1,472 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **2.2 ms** | **4.7 MB** | 1.6 ms | 60 |
| wget | 3.4 ms | 6.1 MB | 2.6 ms | 60 |
| curl | 6.0 ms | 12.6 MB | 5.3 ms | 60 |
| xh | 7.2 ms | 6.6 MB | 6.2 ms | 60 |
| curlie | 7.9 ms | 12.6 MB | 8.0 ms | 60 |
| Restish | 28.2 ms | 28.6 MB | 35.8 ms | 60 |
| HTTPie | 232 ms | 43.3 MB | 232 ms | 13 |
| Newman (Postman) | 640 ms | 156 MB | 744 ms | 7 |
| Bruno CLI | 1,061 ms | 248 MB | 1,474 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **0.8 ms** | **3.2 MB** | 0.6 ms | 60 |
| xh | 1.4 ms | 3.9 MB | 1.2 ms | 60 |
| curlie | 1.5 ms | 2.6 MB | 1.5 ms | 60 |
| wget | 2.4 ms | 5.8 MB | 2.2 ms | 60 |
| curl | 5.3 ms | 13.1 MB | 5.1 ms | 60 |
| Restish | 25.4 ms | 25.9 MB | 33.6 ms | 60 |
| HTTPie | 202 ms | 42.7 MB | 201 ms | 15 |
| Newman (Postman) | 429 ms | 127 MB | 511 ms | 7 |
| Bruno CLI | 916 ms | 236 MB | 1,238 ms | 7 |

### GET, 50 MB to a pipe

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **13.8 ms** | **5.1 MB** | 11.3 ms | 9 |
| wget | 17.3 ms | 6.0 MB | 10.1 ms | 9 |
| curl | 17.6 ms | 12.6 MB | 12.0 ms | 9 |
| curlie | 19.7 ms | 12.7 MB | 16.0 ms | 9 |
| xh | 56.8 ms | 57.1 MB | 75.0 ms | 9 |
| HTTPie | 248 ms | 43.7 MB | 245 ms | 9 |
| Restish | 666 ms | 558 MB | 918 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **50.0 ms** | **12.0 MB** | 48.1 ms | 15 |
| curlie | 57.2 ms | 12.6 MB | 61.2 ms | 15 |
| xh | 537 ms | 10.2 MB | 536 ms | 7 |
| HTTPie | 747 ms | 67.4 MB | 740 ms | 7 |
| Restish | 4,249 ms | 62.2 MB | 4,728 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## Curlew's MCP server

After 200 `send_request` calls it held 4.6 MB. The median call, including the HTTP request, took 0.46 ms.

## Curlew's window

| | |
|---|---:|
| From starting the program to the first picture | 11 ms |
| From a key press to its picture | 1.0 ms |
| Memory at 1200x760 | 11 MB |
| Memory at 1600x900 | 14 MB |
| CPU while nothing happens | 0% |

Medians of 20 starts and 100 keys, taken on the tests' pretend display (`tests/screen.py`). A real display adds its own time to put the picture on the screen. On a real one, the memory was the same. Other desktop clients haven't been measured yet.

## What you download

| | Size | What it is |
|---|---:|---|
| **Curlew** | **3.2 MB** | the program, with its window |
| curlie 1.8.2 | 2.5 MB | the program; it runs curl |
| xh 0.26.3 | 11 MB | the program |
| HTTPie 3.2.4 | 22 MB | Python packages; Python not included |
| Restish 2.3.0 | 34 MB | the program |
| HTTPie Desktop 2025.2.0 | 104 MB | Linux AppImage |
| Bruno 4.4.0 | 175 MB | Linux AppImage |
| Insomnia 13.5.0 | 677 MB | Linux AppImage |

The last three are desktop apps that do much more than Curlew's window does today, so read their sizes with that in mind.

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
