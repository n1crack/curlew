# Benchmarks

Measured on 1 January 2027 with [`bench/run.py`](../bench/run.py). Every single run is in [`runs.csv`](../bench/results/2027-01-01-0.7.1/runs.csv), next to the [medians](../bench/results/2027-01-01-0.7.1/medians.json) and the [machine and versions](../bench/results/2027-01-01-0.7.1/machine.json).

The tables come from [one run](https://github.com/n1crack/curlew/actions/runs/53197874549) of the [Benchmark workflow](../.github/workflows/benchmark.yml) on GitHub's machines, the only one of version 0.7.1. Those of [0.7.0](https://github.com/n1crack/curlew/actions/runs/53186923642), [0.6.0](https://github.com/n1crack/curlew/actions/runs/52778956431) and 0.3.0 ([1](https://github.com/n1crack/curlew/actions/runs/52453428918), [2](https://github.com/n1crack/curlew/actions/runs/52453461632), [3](https://github.com/n1crack/curlew/actions/runs/52455251860)) gave other times and the same picture, except for the 50 MB download: there Curlew, curl and wget change places.

We made Curlew and we made this test, so don't take our word for it: [run it yourself](#run-it-yourself).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.0 ms** | **4.4 MB** | 0.8 ms | 60 |
| wget | 2.7 ms | 4.9 MB | 2.4 ms | 60 |
| curl | 5.3 ms | 10.9 MB | 5.0 ms | 60 |
| xh | 7.4 ms | 6.7 MB | 7.2 ms | 60 |
| curlie | 7.8 ms | 11.0 MB | 8.4 ms | 60 |
| Restish | 28.0 ms | 27.6 MB | 34.4 ms | 60 |
| HTTPie | 256 ms | 38.8 MB | 255 ms | 12 |
| Newman (Postman) | 741 ms | 148 MB | 866 ms | 7 |
| Bruno CLI | 1,315 ms | 227 MB | 1,860 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.4 ms** | **4.6 MB** | 1.1 ms | 60 |
| wget | 2.7 ms | 4.8 MB | 2.4 ms | 60 |
| curl | 5.4 ms | 10.8 MB | 5.1 ms | 60 |
| xh | 7.5 ms | 6.6 MB | 7.3 ms | 60 |
| curlie | 7.8 ms | 10.9 MB | 8.4 ms | 60 |
| Restish | 27.1 ms | 28.3 MB | 33.7 ms | 60 |
| HTTPie | 250 ms | 39.0 MB | 250 ms | 12 |
| Newman (Postman) | 749 ms | 148 MB | 881 ms | 7 |
| Bruno CLI | 1,313 ms | 233 MB | 1,853 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **0.5 ms** | **3.0 MB** | 0.4 ms | 60 |
| xh | 1.2 ms | 3.9 MB | 1.1 ms | 60 |
| curlie | 1.4 ms | 2.6 MB | 1.7 ms | 60 |
| wget | 2.2 ms | 4.7 MB | 2.1 ms | 60 |
| curl | 6.0 ms | 11.7 MB | 5.9 ms | 60 |
| Restish | 25.9 ms | 26.7 MB | 32.8 ms | 60 |
| HTTPie | 199 ms | 38.3 MB | 199 ms | 16 |
| Newman (Postman) | 530 ms | 131 MB | 642 ms | 7 |
| Bruno CLI | 1,183 ms | 217 MB | 1,711 ms | 7 |

### GET, 50 MB to `/dev/null`

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| curl | 18.3 ms | 11.0 MB | 16.3 ms | 40 |
| wget | 19.6 ms | 4.9 MB | 17.5 ms | 40 |
| curlie | 19.7 ms | 10.9 MB | 19.2 ms | 40 |
| **Curlew** | **20.0 ms** | **4.7 MB** | 18.3 ms | 40 |
| xh | 57.5 ms | 57.2 MB | 86.9 ms | 40 |
| HTTPie | 269 ms | 39.0 MB | 267 ms | 12 |
| Restish | 892 ms | 586 MB | 1,323 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **96.0 ms** | **11.3 MB** | 95.6 ms | 15 |
| curlie | 113 ms | 10.9 MB | 120 ms | 15 |
| xh | 778 ms | 10.3 MB | 778 ms | 7 |
| HTTPie | 1,279 ms | 66.9 MB | 1,279 ms | 7 |
| Restish | 8,071 ms | 60.1 MB | 8,663 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## The same, measured by BenchExec

[BenchExec](https://github.com/sosy-lab/benchexec) is a measuring tool from research, made by people who have nothing to do with Curlew. It reads CPU time and memory from Linux itself.

| | CPU time, GET | CPU time, 50 MB | Memory, GET | Memory, 50 MB |
|---|---:|---:|---:|---:|
| *nothing (`/bin/true`)* | 2.7 ms | 2.7 ms | 0.3 MB | 0.3 MB |
| **Curlew** | **3.1 ms** | **20.0 ms** | **0.7 MB** | **2.1 MB** |
| wget | 4.8 ms | 18.1 ms | 1.5 MB | 2.5 MB |
| curl | 7.9 ms | 19.9 ms | 1.8 MB | 3.3 MB |
| xh | 9.5 ms | 93.0 ms | 1.5 MB | 52.6 MB |
| curlie | 11.1 ms | 23.6 ms | 3.2 MB | 4.7 MB |
| Restish | 37.4 ms | 1,209 ms | 9.1 MB | 598 MB |
| HTTPie | 300 ms | 317 ms | 48.0 MB | 48.0 MB |
| Newman (Postman) | 880 ms | n/a | 102 MB | n/a |
| Bruno CLI | 1,870 ms | n/a | 183 MB | n/a |

- The first row is a program that does nothing. It shows what is part of every number here: a few milliseconds of CPU time, and more noise than in the tables above.
- **For the 50 MB download, wget, curl and Curlew need about the same CPU time.** In the table above Curlew finished fourth, 1.7 ms after curl.
- Memory is mostly lower than above, because BenchExec counts what a run adds. System libraries that are already in memory don't count. HTTPie and Restish come out higher in places; we haven't looked into why.
- Its wall time isn't in the table. BenchExec spends about 8 ms around each run, which hides programs this short. The values are in `runs.csv`.

## Curlew's MCP server

After 200 `send_request` calls it held 4.5 MB. The median call, including the HTTP request, took 0.44 ms.

## Curlew's window

| | |
|---|---:|
| From starting the program to the first picture | 9.6 ms |
| From a key press to its picture | 0.6 ms |
| Memory at 1200x760, at rest | 9.5 MB |
| Memory at 1600x900, at rest | 11.5 MB |
| CPU while nothing happens | 0% |

Medians of 15 starts and 100 keys with [`tools/window.py`](../tools/window.py), in the same run, on the tests' pretend display (`tests/screen.py`). A real display adds its own time to put the picture on the screen. Other desktop clients haven't been measured yet.

On a Mac with a sharp screen the window takes about 45 MB, and 32 MB after ten seconds without work (`footprint`, 1200x760 on an M2 Max).

## Since version 0.1.0

Both programs on the same machine, in the same run. The window grew a lot. On the command line a small GET got faster, this download got slower, and both use a little more memory.

| | 0.1.0 | 0.7.1 |
|---|---:|---:|
| GET, small JSON | 1.4 ms, 3.1 MB | 1.0 ms, 4.4 MB |
| GET, 50 MB | 14.4 ms, 3.8 MB | 20.0 ms, 4.7 MB |
| 1 MB of JSON, coloured | 100 ms, 9.1 MB | 96.0 ms, 11.3 MB |
| MCP server | 0.42 ms, 3.0 MB | 0.44 ms, 4.5 MB |

The numbers in earlier copies of this page came from [another machine](../bench/results/2026-12-28/machine.json), a laptop processor under WSL2, so don't compare them with these.

## What you download

| | Size | What it is |
|---|---:|---|
| **Curlew 0.7.1** | **5.9 MB** | the program, with its window |
| curlie 1.8.2 | 2.5 MB | the program; it runs curl |
| xh 0.26.3 | 11 MB | the program |
| HTTPie 3.2.4 | 22 MB | Python packages; Python not included |
| Restish 2.3.0 | 34 MB | the program |
| HTTPie Desktop 2025.2.0 | 104 MB | Linux AppImage |
| Bruno 4.4.0 | 175 MB | Linux AppImage |
| Insomnia 13.5.0 | 677 MB | Linux AppImage |

The last three are desktop apps that do much more than Curlew's window does today, so read their sizes with that in mind.

## Method

- **Machine:** one of GitHub's shared runners (`ubuntu-24.04`): 4 threads of an AMD EPYC 7763, 16 GB, Linux 7.0.
- **Versions:** Curlew 0.7.1, the program in the release (one you build yourself uses the system's C library: it starts a little slower and uses about 1.5 MB more), curl 8.5.0, wget 1.21.4, xh 0.26.3, curlie 1.8.2, HTTPie 3.2.4, Restish 2.3.0, Newman 6.2.3, Bruno CLI 4.4.0.
- **Server:** a small Python server inside the script, on the same machine, over plain HTTP. Its own time is part of every result and the same for all.
- **Time:** from starting the program to its exit, median. The tools take turns, so a busy moment hits all of them. The first round is thrown away.
- **Runs:** up to 60 for small requests, 40 for the download and 15 for the coloured JSON. A tool that has used 3 seconds in one test stops after at least 7 runs.
- **Memory:** the highest resident memory `/usr/bin/time` reports, median of 3 or 5 runs. Shared system libraries count, which weighs on curl and curlie.
- **Defaults:** each tool ran with its normal settings. A tuned setup may be faster.

## Run it yourself

On Linux x86-64, in a copy of this repository, with [Curlew](../README.md#install) at `~/.local/bin/curlew`:

```sh
bench/tools.sh ~/bench-tools       # the other tools, in the versions above; curl and wget are your system's
PATH="$HOME/bench-tools/bin:$PATH" systemd-run --user --scope -p Delegate=yes \
    ~/bench-tools/python/bin/python bench/run.py ~/.local/bin/curlew --benchexec --out my-results
```

It takes about six minutes; `--quick` is shorter and rougher. `systemd-run` is only there for BenchExec. Without it and `--benchexec`, plain `python3 bench/run.py ~/.local/bin/curlew` works too.

Different numbers? Please [open an issue](https://github.com/n1crack/curlew/issues) with the three files from `my-results`, also when Curlew loses. The same test can be started on GitHub's machines from the [Benchmark workflow](../.github/workflows/benchmark.yml); those machines are shared, so their numbers move more.

## What this doesn't show

- GitHub's machines are shared, so expect the numbers to move. On the 50 MB download Curlew was first in three of six runs, level with curl and wget in one, and behind them in the two newest.
- Real servers are far away. Over the internet, a few milliseconds of start-up rarely matter, except in scripts that send many requests.
- HTTPS, connection reuse and HTTP/2 weren't measured. Curlew uses HTTP/2 only when you ask for it.
- Hurl is missing: its release needs a system library that this Linux version no longer has.
