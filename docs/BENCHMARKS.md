# Benchmarks

Measured on 30 December 2026 with [`bench/run.py`](../bench/run.py). Every single run is in [`runs.csv`](../bench/results/2026-12-30/runs.csv), next to the [medians](../bench/results/2026-12-30/medians.json) and the [machine and versions](../bench/results/2026-12-30/machine.json).

The tables come from [one run](https://github.com/n1crack/curlew/actions/runs/52778956431) of the [Benchmark workflow](../.github/workflows/benchmark.yml) on GitHub's machines, the only one of version 0.6.0. [Three](https://github.com/n1crack/curlew/actions/runs/52453428918) [of](https://github.com/n1crack/curlew/actions/runs/52453461632) [0.3.0](https://github.com/n1crack/curlew/actions/runs/52455251860) on other processors gave other times and the same picture.

We made Curlew and we made this test, so don't take our word for it: [run it yourself](#run-it-yourself).

### GET, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.4 ms** | **4.6 MB** | 1.1 ms | 60 |
| wget | 3.0 ms | 5.0 MB | 2.6 ms | 60 |
| curl | 5.3 ms | 10.9 MB | 5.0 ms | 60 |
| xh | 6.8 ms | 6.7 MB | 6.6 ms | 60 |
| curlie | 7.5 ms | 10.9 MB | 8.1 ms | 60 |
| Restish | 25.0 ms | 28.4 MB | 30.0 ms | 60 |
| HTTPie | 237 ms | 38.6 MB | 236 ms | 13 |
| Newman (Postman) | 671 ms | 148 MB | 796 ms | 7 |
| Bruno CLI | 1,176 ms | 232 MB | 1,677 ms | 7 |

### POST, small JSON

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **1.4 ms** | **4.6 MB** | 1.2 ms | 60 |
| wget | 2.9 ms | 5.0 MB | 2.6 ms | 60 |
| curl | 5.4 ms | 10.9 MB | 5.1 ms | 60 |
| xh | 6.9 ms | 6.6 MB | 6.7 ms | 60 |
| curlie | 7.7 ms | 10.8 MB | 8.2 ms | 60 |
| Restish | 24.2 ms | 28.4 MB | 29.7 ms | 60 |
| HTTPie | 232 ms | 38.6 MB | 232 ms | 13 |
| Newman (Postman) | 638 ms | 148 MB | 753 ms | 7 |
| Bruno CLI | 1,139 ms | 232 MB | 1,611 ms | 7 |

### Start and exit (`--version`)

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **0.5 ms** | **2.9 MB** | 0.4 ms | 60 |
| xh | 1.2 ms | 3.9 MB | 1.1 ms | 60 |
| curlie | 1.3 ms | 2.5 MB | 1.5 ms | 60 |
| wget | 2.5 ms | 4.8 MB | 2.3 ms | 60 |
| curl | 5.8 ms | 11.8 MB | 5.7 ms | 60 |
| Restish | 22.1 ms | 26.6 MB | 27.9 ms | 60 |
| HTTPie | 181 ms | 38.0 MB | 181 ms | 17 |
| Newman (Postman) | 483 ms | 131 MB | 593 ms | 7 |
| Bruno CLI | 1,088 ms | 216 MB | 1,569 ms | 7 |

### GET, 50 MB to a pipe

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **13.9 ms** | **5.3 MB** | 13.2 ms | 9 |
| wget | 17.8 ms | 5.0 MB | 11.0 ms | 9 |
| curl | 19.5 ms | 10.8 MB | 15.2 ms | 9 |
| curlie | 21.0 ms | 10.9 MB | 18.3 ms | 9 |
| xh | 53.9 ms | 57.3 MB | 79.2 ms | 9 |
| HTTPie | 245 ms | 38.8 MB | 243 ms | 9 |
| Restish | 924 ms | 563 MB | 1,069 ms | 7 |

### GET, 1 MB of JSON, formatted and coloured in a terminal

| | Time | Peak memory | CPU time | Runs |
|---|---:|---:|---:|---:|
| **Curlew** | **88.8 ms** | **11.2 MB** | 88.4 ms | 15 |
| curlie | 99.3 ms | 10.9 MB | 105 ms | 15 |
| xh | 641 ms | 10.3 MB | 642 ms | 7 |
| HTTPie | 1,059 ms | 66.6 MB | 1,059 ms | 7 |
| Restish | 6,653 ms | 62.4 MB | 7,160 ms | 7 |

curl and wget don't format JSON, so they aren't in the last table. Newman and Bruno CLI are only in the ones their collections can express.

## The same, measured by BenchExec

[BenchExec](https://github.com/sosy-lab/benchexec) is a measuring tool from research, made by people who have nothing to do with Curlew. It reads CPU time and memory from Linux itself.

| | CPU time, GET | CPU time, 50 MB | Memory, GET | Memory, 50 MB |
|---|---:|---:|---:|---:|
| *nothing (`/bin/true`)* | 2.4 ms | 2.7 ms | 0.3 MB | 0.3 MB |
| **Curlew** | **3.2 ms** | **18.9 ms** | **1.0 MB** | **2.8 MB** |
| wget | 4.6 ms | 14.4 ms | 1.5 MB | 2.1 MB |
| curl | 7.7 ms | 18.3 ms | 1.8 MB | 3.4 MB |
| xh | 8.8 ms | 89.5 ms | 1.5 MB | 52.4 MB |
| curlie | 10.5 ms | 21.7 ms | 3.3 MB | 4.7 MB |
| Restish | 33.0 ms | 1,078 ms | 9.0 MB | 575 MB |
| HTTPie | 274 ms | 285 ms | 47.9 MB | 47.9 MB |
| Newman (Postman) | 763 ms | n/a | 102 MB | n/a |
| Bruno CLI | 1,598 ms | n/a | 183 MB | n/a |

- The first row is a program that does nothing. It shows what is part of every number here: a few milliseconds of CPU time, and more noise than in the tables above.
- **For the 50 MB download, wget needs the least CPU time** here, and Curlew about as much as curl. In the table above Curlew was the first to finish.
- Memory is mostly lower than above, because BenchExec counts what a run adds. System libraries that are already in memory don't count. HTTPie and Restish come out higher in places; we haven't looked into why.
- Its wall time isn't in the table. BenchExec spends about 8 ms around each run, which hides programs this short. The values are in `runs.csv`.

## Curlew's MCP server

After 200 `send_request` calls it held 4.3 MB. The median call, including the HTTP request, took 0.39 ms.

## Curlew's window

| | |
|---|---:|
| From starting the program to the first picture | 7.8 ms |
| From a key press to its picture | 0.6 ms |
| Memory at 1200x760, at rest | 9.4 MB |
| Memory at 1600x900, at rest | 11.5 MB |
| CPU while nothing happens | 0% |

Medians of 15 starts and 100 keys with [`tools/window.py`](../tools/window.py), in the same run, on the tests' pretend display (`tests/screen.py`). A real display adds its own time to put the picture on the screen. Other desktop clients haven't been measured yet.

On a Mac with a sharp screen the window takes about 45 MB, and 32 MB after ten seconds without work (`footprint`, 1200x760 on an M2 Max).

## Since version 0.1.0

Both programs on the same machine, in the same run. The window grew a lot; the command line stayed as fast and uses a little more memory.

| | 0.1.0 | 0.6.0 |
|---|---:|---:|
| GET, small JSON | 1.4 ms, 3.1 MB | 1.4 ms, 4.6 MB |
| GET, 50 MB | 15.7 ms, 3.8 MB | 13.9 ms, 5.3 MB |
| 1 MB of JSON, coloured | 93.5 ms, 9.1 MB | 88.8 ms, 11.2 MB |
| MCP server | 0.37 ms, 3.0 MB | 0.39 ms, 4.3 MB |

The numbers in earlier copies of this page came from [another machine](../bench/results/2026-12-28/machine.json), a laptop processor under WSL2, so don't compare them with these.

## What you download

| | Size | What it is |
|---|---:|---|
| **Curlew 0.6.0** | **5.8 MB** | the program, with its window |
| curlie 1.8.2 | 2.5 MB | the program; it runs curl |
| xh 0.26.3 | 11 MB | the program |
| HTTPie 3.2.4 | 22 MB | Python packages; Python not included |
| Restish 2.3.0 | 34 MB | the program |
| HTTPie Desktop 2025.2.0 | 104 MB | Linux AppImage |
| Bruno 4.4.0 | 175 MB | Linux AppImage |
| Insomnia 13.5.0 | 677 MB | Linux AppImage |

The last three are desktop apps that do much more than Curlew's window does today, so read their sizes with that in mind.

## Method

- **Machine:** one of GitHub's shared runners (`ubuntu-24.04`): 4 threads of an AMD EPYC 9V74, 16 GB, Linux 7.0.
- **Versions:** Curlew 0.6.0, the program in the release (one you build yourself uses the system's C library: it starts a little slower and uses about 1.5 MB more), curl 8.5.0, wget 1.21.4, xh 0.26.3, curlie 1.8.2, HTTPie 3.2.4, Restish 2.3.0, Newman 6.2.3, Bruno CLI 4.4.0.
- **Server:** a small Python server inside the script, on the same machine, over plain HTTP. Its own time is part of every result and the same for all.
- **Time:** from starting the program to its exit, median. The tools take turns, so a busy moment hits all of them. The first round is thrown away.
- **Runs:** up to 60 for small requests, 9 for the download and 15 for the coloured JSON. A tool that has used 3 seconds in one test stops after at least 7 runs.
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

- GitHub's machines are shared, so expect the numbers to move. On the 50 MB download Curlew was first on three of the four machines; on the other, curl and wget were level with it.
- Real servers are far away. Over the internet, a few milliseconds of start-up rarely matter, except in scripts that send many requests.
- HTTPS, connection reuse and HTTP/2 weren't measured. Curlew uses HTTP/2 only when you ask for it.
- Hurl is missing: its release needs a system library that this Linux version no longer has.
