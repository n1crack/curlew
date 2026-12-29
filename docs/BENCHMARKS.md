# Benchmarks

Measured on 28 December 2026 with [`bench/run.py`](../bench/run.py). Every single run is in [`runs.csv`](../bench/results/2026-12-28/runs.csv), next to the [medians](../bench/results/2026-12-28/medians.json) and the [machine and versions](../bench/results/2026-12-28/machine.json).

We made Curlew and we made this test, so don't take our word for it: [run it yourself](#run-it-yourself).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.8 ms** | **3.1 MB** | 1.2 ms | 60 |
| wget | 3.3 ms | 6.0 MB | 2.5 ms | 60 |
| curl | 5.9 ms | 12.5 MB | 5.1 ms | 60 |
| xh | 6.8 ms | 6.7 MB | 5.8 ms | 60 |
| curlie | 7.7 ms | 12.5 MB | 7.6 ms | 60 |
| Restish | 27.2 ms | 27.9 MB | 34.3 ms | 60 |
| HTTPie | 217 ms | 40.3 MB | 216 ms | 14 |
| Newman (Postman) | 638 ms | 150 MB | 741 ms | 7 |
| Bruno CLI | 1,032 ms | 248 MB | 1,458 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.7 ms** | **3.1 MB** | 1.1 ms | 60 |
| wget | 3.3 ms | 6.0 MB | 2.5 ms | 60 |
| curl | 5.8 ms | 12.5 MB | 5.0 ms | 60 |
| xh | 6.9 ms | 6.6 MB | 5.8 ms | 60 |
| curlie | 7.5 ms | 12.5 MB | 7.5 ms | 60 |
| Restish | 26.5 ms | 27.6 MB | 33.8 ms | 60 |
| HTTPie | 215 ms | 40.4 MB | 214 ms | 14 |
| Newman (Postman) | 628 ms | 150 MB | 726 ms | 7 |
| Bruno CLI | 1,025 ms | 248 MB | 1,452 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **0.6 ms** | **2.0 MB** | 0.4 ms | 60 |
| xh | 1.5 ms | 3.9 MB | 1.2 ms | 60 |
| curlie | 1.7 ms | 2.6 MB | 1.6 ms | 60 |
| wget | 2.4 ms | 5.8 MB | 2.2 ms | 60 |
| curl | 5.6 ms | 13.1 MB | 5.4 ms | 60 |
| Restish | 25.1 ms | 26.8 MB | 32.8 ms | 60 |
| HTTPie | 186 ms | 40.1 MB | 186 ms | 17 |
| Newman (Postman) | 434 ms | 127 MB | 520 ms | 7 |
| Bruno CLI | 922 ms | 237 MB | 1,236 ms | 7 |

### GET, 50 MB to a pipe

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **12.0 ms** | **3.8 MB** | 11.1 ms | 9 |
| wget | 16.7 ms | 6.1 MB | 9.9 ms | 9 |
| curl | 17.9 ms | 12.6 MB | 12.8 ms | 9 |
| curlie | 19.6 ms | 12.6 MB | 15.7 ms | 9 |
| xh | 53.5 ms | 57.3 MB | 71.9 ms | 9 |
| HTTPie | 229 ms | 40.6 MB | 224 ms | 9 |
| Restish | 960 ms | 539 MB | 1,292 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| curlie | 55.5 ms | 12.6 MB | 60.4 ms | 15 |
| **Curlew** | **56.0 ms** | **9.1 MB** | 54.8 ms | 15 |
| xh | 539 ms | 10.3 MB | 539 ms | 7 |
| HTTPie | 922 ms | 69.8 MB | 912 ms | 7 |
| Restish | 4,196 ms | 62.6 MB | 4,651 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## The same, measured by BenchExec

[BenchExec](https://github.com/sosy-lab/benchexec) is a measuring tool from research, made by people who have nothing to do with Curlew. It reads CPU time and memory from Linux itself.

| | CPU time, GET | CPU time, 50 MB | Memory, GET | Memory, 50 MB |
|---|---:|---:|---:|---:|
| *nothing (`/bin/true`)* | 3.2 ms | 3.4 ms | 0.3 MB | 0.3 MB |
| **Curlew** | **4.9 ms** | **21.3 ms** | **1.0 MB** | **3.3 MB** |
| wget | 5.9 ms | 16.6 ms | 1.4 MB | 3.1 MB |
| curl | 9.2 ms | 21.7 ms | 2.0 MB | 3.5 MB |
| xh | 10.4 ms | 86.1 ms | 1.5 MB | 52.6 MB |
| curlie | 13.5 ms | 27.0 ms | 4.0 MB | 5.6 MB |
| Restish | 46.4 ms | 1,066 ms | 10.2 MB | 565 MB |
| HTTPie | 238 ms | 255 ms | 49.0 MB | 49.3 MB |
| Newman (Postman) | 751 ms | n/a | 105 MB | n/a |
| Bruno CLI | 1,725 ms | n/a | 202 MB | n/a |

- The first row is a program that does nothing. It shows what is part of every number here: a few milliseconds of CPU time, and more noise than in the tables above.
- **wget needs less CPU time than Curlew for the 50 MB download** here, and curl about the same. In the table above Curlew was the first to finish.
- Memory is mostly lower than above, because BenchExec counts what a run adds. System libraries that are already in memory don't count. HTTPie comes out higher; we haven't looked into why.
- Its wall time isn't in the table. BenchExec spends about 25 ms around each run, which hides programs this short. The values are in `runs.csv`.

## Curlew's MCP server

After 200 `send_request` calls it held 3.0 MB. The median call, including the HTTP request, took 0.51 ms.

## Curlew's window

| | |
|---|---:|
| From starting the program to the first picture | 10 ms |
| From a key press to its picture | 1.1 ms |
| Memory at 1200x760, at rest (at most) | 6.6 MB (9.8 MB) |
| Memory at 1600x900, at rest (at most) | 8.6 MB (13.7 MB) |
| CPU while nothing happens | 0% |

These are from version 0.1.0. Version 0.3.0, whose window does much more, took 6.7 ms to its first picture and 8.2 MB at rest at 1200x760 on GitHub's Linux machine (`tools/window.py`, median of 15 starts).

Medians of 20 starts and 100 keys, taken on the tests' pretend display (`tests/screen.py`). A real display adds its own time to put the picture on the screen. On a real one, the memory was the same. Other desktop clients haven't been measured yet.

## What you download

| | Size | What it is |
|---|---:|---|
| **Curlew 0.3.0** | **4.0 MB** | the program, with its window |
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
- **Versions:** Curlew 0.1.0, the program in the release (one you build yourself uses the system's C library: it starts a little slower and uses about 1.5 MB more), curl 8.18.0, wget 1.25.0, xh 0.26.3, curlie 1.8.2, HTTPie 3.2.4, Restish 2.3.0, Newman 6.2.3, Bruno CLI 4.4.0.
- **Server:** a small Python server inside the script, on the same machine, over plain HTTP. Its own time is part of every result and the same for all.
- **Time:** from starting the program to its exit, median. The tools take turns, so a busy moment hits all of them. The first round is thrown away.
- **Runs:** up to 60 for small requests, 9 for the download and 15 for the coloured JSON. A tool that has used 3 seconds in one test stops after at least 7 runs.
- **Memory:** the highest resident memory `/usr/bin/time` reports, median of 3 or 5 runs. Shared system libraries count, which weighs on curl and curlie.
- **Defaults:** each tool ran with its normal settings. A tuned setup may be faster.

## Run it yourself

On Linux x86-64, in a copy of this repository, with [Curlew](../README.md#install) at `~/.local/bin/curlew`:

```sh
bench/tools.sh ~/bench-tools       # the other tools, in the versions below
PATH="$HOME/bench-tools/bin:$PATH" systemd-run --user --scope -p Delegate=yes \
    ~/bench-tools/python/bin/python bench/run.py ~/.local/bin/curlew --benchexec --out my-results
```

It takes about six minutes; `--quick` is shorter and rougher. `systemd-run` is only there for BenchExec. Without it and `--benchexec`, plain `python3 bench/run.py ~/.local/bin/curlew` works too.

Different numbers? Please [open an issue](https://github.com/n1crack/curlew/issues) with the three files from `my-results`, also when Curlew loses. The same test can be started on GitHub's machines from the [Benchmark workflow](../.github/workflows/benchmark.yml); those machines are shared, so their numbers move more.

## What this doesn't show

- The machine was in normal use, so expect the numbers to move. In a separate earlier run, Curlew and curl were level on the 50 MB download. We repeated this run twice: once because other work had slowed every tool, and once because Curlew itself turned out slow at large downloads and we fixed that first.
- Real servers are far away. Over the internet, a few milliseconds of start-up rarely matter, except in scripts that send many requests.
- HTTPS, connection reuse and HTTP/2 weren't measured. The measured version of Curlew, 0.1.0, had neither reuse nor HTTP/2; curl has both.
- Hurl is missing: its release needs a system library that this Linux version no longer has.
