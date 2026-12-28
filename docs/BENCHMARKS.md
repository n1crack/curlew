# Benchmarks

Measured on 28 December 2026 with [`bench/run.py`](../bench/run.py). Every single run is in [`runs.csv`](../bench/results/2026-12-28/runs.csv), next to the [medians](../bench/results/2026-12-28/medians.json) and the [machine and versions](../bench/results/2026-12-28/machine.json).

We made Curlew and we made this test, so don't take our word for it: [run it yourself](#run-it-yourself).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **2.2 ms** | **4.6 MB** | 1.6 ms | 60 |
| wget | 3.4 ms | 6.1 MB | 2.6 ms | 60 |
| curl | 6.1 ms | 12.5 MB | 5.3 ms | 60 |
| xh | 7.3 ms | 6.7 MB | 6.3 ms | 60 |
| curlie | 8.0 ms | 12.5 MB | 8.3 ms | 60 |
| Restish | 28.5 ms | 28.3 MB | 37.2 ms | 60 |
| HTTPie | 230 ms | 40.3 MB | 230 ms | 13 |
| Newman (Postman) | 671 ms | 149 MB | 770 ms | 7 |
| Bruno CLI | 1,102 ms | 248 MB | 1,554 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **2.1 ms** | **4.8 MB** | 1.5 ms | 60 |
| wget | 3.2 ms | 6.0 MB | 2.5 ms | 60 |
| curl | 5.9 ms | 12.6 MB | 5.1 ms | 60 |
| xh | 7.1 ms | 6.6 MB | 6.1 ms | 60 |
| curlie | 7.8 ms | 12.6 MB | 8.1 ms | 60 |
| Restish | 27.3 ms | 27.8 MB | 35.2 ms | 60 |
| HTTPie | 221 ms | 40.3 MB | 221 ms | 14 |
| Newman (Postman) | 634 ms | 149 MB | 739 ms | 7 |
| Bruno CLI | 1,070 ms | 248 MB | 1,500 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **0.9 ms** | **3.3 MB** | 0.7 ms | 60 |
| xh | 1.5 ms | 3.9 MB | 1.3 ms | 60 |
| curlie | 1.8 ms | 2.6 MB | 1.6 ms | 60 |
| wget | 2.4 ms | 5.8 MB | 2.2 ms | 60 |
| curl | 5.5 ms | 13.1 MB | 5.3 ms | 60 |
| Restish | 25.9 ms | 26.7 MB | 34.1 ms | 60 |
| HTTPie | 190 ms | 40.1 MB | 190 ms | 16 |
| Newman (Postman) | 457 ms | 126 MB | 549 ms | 7 |
| Bruno CLI | 997 ms | 237 MB | 1,349 ms | 7 |

### GET, 50 MB to a pipe

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **13.4 ms** | **5.1 MB** | 11.1 ms | 9 |
| wget | 16.2 ms | 6.1 MB | 9.4 ms | 9 |
| curl | 17.0 ms | 12.7 MB | 11.7 ms | 9 |
| curlie | 19.4 ms | 12.6 MB | 15.6 ms | 9 |
| xh | 54.8 ms | 57.2 MB | 73.8 ms | 9 |
| HTTPie | 234 ms | 40.3 MB | 231 ms | 9 |
| Restish | 727 ms | 536 MB | 993 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **48.2 ms** | **12.1 MB** | 46.9 ms | 15 |
| curlie | 57.2 ms | 12.5 MB | 62.4 ms | 15 |
| xh | 546 ms | 10.3 MB | 545 ms | 7 |
| HTTPie | 919 ms | 69.6 MB | 914 ms | 7 |
| Restish | 4,314 ms | 63.5 MB | 4,802 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## The same, measured by BenchExec

[BenchExec](https://github.com/sosy-lab/benchexec) is a measuring tool from research, made by people who have nothing to do with Curlew. It reads CPU time and memory from Linux itself.

| | CPU time, GET | CPU time, 50 MB | Memory, GET | Memory, 50 MB |
|---|---:|---:|---:|---:|
| *nothing (`/bin/true`)* | 2.6 ms | 2.4 ms | 0.3 MB | 0.3 MB |
| **Curlew** | **4.0 ms** | **16.6 ms** | **1.0 MB** | **3.1 MB** |
| wget | 5.3 ms | 16.3 ms | 1.5 MB | 3.0 MB |
| curl | 9.0 ms | 19.0 ms | 2.0 MB | 3.6 MB |
| xh | 9.9 ms | 86.8 ms | 1.5 MB | 52.5 MB |
| curlie | 12.8 ms | 23.4 ms | 4.0 MB | 5.7 MB |
| Restish | 44.8 ms | 1,056 ms | 10.2 MB | 555 MB |
| HTTPie | 290 ms | 249 ms | 49.0 MB | 49.4 MB |
| Newman (Postman) | 883 ms | n/a | 104 MB | n/a |
| Bruno CLI | 2,010 ms | n/a | 201 MB | n/a |

- The first row is a program that does nothing. It shows what is part of every number here: a few milliseconds of CPU time, and more noise than in the tables above.
- **wget and Curlew are level on the 50 MB download** here, with wget a hair ahead in both columns.
- Memory is mostly lower than above, because BenchExec counts what a run adds. System libraries that are already in memory don't count. HTTPie comes out higher; we haven't looked into why.
- Its wall time isn't in the table. BenchExec spends about 25 ms around each run, which hides programs this short. The values are in `runs.csv`.

## Curlew's MCP server

After 200 `send_request` calls it held 4.4 MB. The median call, including the HTTP request, took 0.49 ms.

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
| **Curlew** | **3.3 MB** | the program, with its window |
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

## Run it yourself

On Linux x86-64, with [Curlew built](../README.md#install):

```sh
bench/tools.sh ~/bench-tools       # the other tools, in the versions below
PATH="$HOME/bench-tools/bin:$PATH" systemd-run --user --scope -p Delegate=yes \
    ~/bench-tools/python/bin/python bench/run.py ./curlew --benchexec --out my-results
```

It takes about six minutes; `--quick` is shorter and rougher. `systemd-run` is only there for BenchExec. Without it and `--benchexec`, plain `python3 bench/run.py ./curlew` works too.

Different numbers? Please [open an issue](https://github.com/n1crack/curlew/issues) with the three files from `my-results`, also when Curlew loses. The same test can be started on GitHub's machines from the [Benchmark workflow](../.github/workflows/benchmark.yml); those machines are shared, so their numbers move more.

## What this doesn't show

- The machine was in normal use, so expect the numbers to move. In a separate earlier run, Curlew and curl were level on the 50 MB download.
- Real servers are far away. Over the internet, a few milliseconds of start-up rarely matter, except in scripts that send many requests.
- HTTPS, connection reuse and HTTP/2 weren't measured. curl supports reuse and HTTP/2; Curlew doesn't yet.
- Hurl is missing: its release needs a system library that this Linux version no longer has.
