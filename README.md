# OSim - Operating System Resource Management Simulator

An integrated **Python + Bash** application that simulates four core OS
resource-management areas and produces comparison tables, labelled charts and
an automatic observations report. One project, one menu, one shared logger,
validator and reporting layer - not separate programs.

| Area | Algorithms |
|---|---|
| **CPU scheduling** | FCFS, SJF, SRTF, Priority (non-preemptive + preemptive), Round Robin |
| **Memory** | Page replacement: FIFO, LRU, Optimal, Clock - Belady's anomaly - Partition allocation: first/best/worst/next fit |
| **Deadlock** | Banker's algorithm (safety + resource-request) - deadlock detection |
| **Storage** | Disk scheduling: FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK |
| **Reporting** | Text tables, ASCII Gantt, CSV, 13 matplotlib charts, auto-generated report |

## Requirements
* Linux/macOS (or WSL) with **Bash** and **Python 3.8+**
* `matplotlib` for charts (optional - everything else runs on the standard library),
  `Pillow` only for regenerating screenshots

```bash
./run.sh setup        # pip install -r requirements.txt   (once)
```

## Quick start
```bash
chmod +x run.sh scripts/*.sh
./run.sh              # interactive menu
./run.sh all          # full analysis -> outputs/charts, outputs/reports
./run.sh demo         # regenerate every trace in outputs/traces/
./run.sh test         # 74 automated tests
./run.sh snapshot     # real host memory/CPU/processes via Bash
./run.sh logs         # activity-log summary via Bash (awk/grep)
./run.sh screenshots  # render screenshots/ from the traces
./run.sh clean        # delete generated files
```

### Direct CLI (same code the menu uses)
```bash
python3 main.py schedule --algo rr --quantum 3
python3 main.py schedule --input data/processes.json --algo all
python3 main.py memory   --mode pages --frames 4 --algo lru
python3 main.py memory   --mode belady          # also: --mode alloc
python3 main.py deadlock --request P1 1 0 2     # also: --mode detect
python3 main.py disk     --algo cscan
python3 main.py live                            # schedule real host processes
python3 main.py analyze
```
Exit codes: `0` success, `2` invalid input/data (clean one-line message), `1` internal error (logged).

## Menu flow
```
MAIN MENU
 1 CPU scheduling      -> compare all | one algorithm | manual entry | LIVE host processes (Bash)
 2 Memory management   -> page replacement (sample/own) | Belady's anomaly | partition allocation
 3 Deadlock handling   -> Banker's safety + requests | own request | detection scenarios
 4 Storage             -> compare all algorithms | own request queue
 5 Full analysis       -> tables + 13 charts + observations report
 6 Live system snapshot (Bash)      7 Activity-log summary (Bash)      0 Exit
```
Every prompt validates input and re-asks (max 5 bad attempts), Ctrl-D/EOF exits cleanly.

## Where Bash is integrated
| Script | Called from | Purpose |
|---|---|---|
| `run.sh` | user | dependency check, command dispatcher, test runner |
| `scripts/sysinfo.sh` | `osim/bridge.py` | reads `/proc/meminfo`, `ps`, `df`, `nproc` -> JSON; feeds menu 6 and the **live-process scheduling** workload |
| `scripts/log_summary.sh` | `osim/bridge.py` | `awk`/`grep` analysis of `outputs/logs/osim.log` (menu 7) |
| `scripts/demo.sh` | `./run.sh demo` | regenerates all output traces incl. invalid-input and scripted-menu runs |

## Project layout
```
main.py                CLI entry point (argparse; exit-code handling)
run.sh                 Bash front-end
osim/
  models.py            Process, BankerState dataclasses
  validation.py        all input validation (ValidationError with clear messages)
  errors.py            OSimError / ValidationError / DataFileError / BridgeError
  logger.py            activity logging -> outputs/logs/osim.log
  scheduler.py  memory.py  deadlock.py  storage.py     the four modules
  reporting.py         tables, Gantt, CSV, charts
  analysis.py          datasets, comparisons, observations, report generation
  bridge.py            Python <-> Bash (subprocess, timeouts, error mapping)
  app.py               actions + interactive menu shared with CLI
scripts/               sysinfo.sh, log_summary.sh, demo.sh
data/                  sample inputs (*.json) and data/invalid/ (bad inputs for demos)
tests/                 74 unit + integration tests
tools/                 make_screenshots.py, make_test_table.py
outputs/               traces/ charts/ reports/ logs/    (generated evidence)
screenshots/           terminal screenshots + key charts
REPORT.md / REPORT.docx   concise project report        TEST_CASES.md   test catalogue
```

## Input formats (JSON, see `data/`)
```jsonc
// processes.json
{"quantum": 4, "processes": [{"pid":"P1","arrival":0,"burst":8,"priority":3}]}
// memory.json   {"reference_string":[...], "frames":3, "partitions":[...], "process_sizes":[...]}
// deadlock.json {"banker":{"available","allocation","max","requests":[...]}, "detection_scenarios":[...]}
// disk.json     {"disk_size":200, "head":53, "direction":"up", "requests":[...]}
```
Validation limits: <=200 processes, burst>=1, <=64 frames, <=5000 references, <=20
resource types, <=2000 disk requests; heads/requests must lie inside the disk.

## Conventions worth knowing
* Lower priority number = higher priority. Ties: earlier arrival, then input order.
* Context switch = change of running PID between consecutive CPU slices.
* SCAN/C-SCAN run to the physical disk edge; LOOK/C-LOOK stop at the last request.
  C-SCAN/C-LOOK return jumps are **counted** as head movement.
* Fixed-partition allocation: one process per partition. External fragmentation =
  free memory that exists in total but cannot host a waiting process.
* *Live* workload mapping (arrival = start order, burst = CPU seconds, priority = nice) is
  a deliberate synthetic mapping; on a quiet machine many bursts will be equal.
* Screenshots are rendered from the real captured output by `tools/make_screenshots.py`
  (headless build). Retake them in your own terminal if your institute requires native ones.

## Evidence map (for marking)
| Phase | Evidence |
|---|---|
| 1 Design | this README, `REPORT.md` sections 1-3, `osim/models.py` |
| 2 Modules | `osim/{scheduler,memory,deadlock,storage}.py`, menu in `osim/app.py`, Bash in `scripts/` |
| 3 Analysis | `outputs/reports/analysis_tables.txt`, `analysis_report.md`, `outputs/charts/*.png` |
| 4 Testing | `tests/`, `TEST_CASES.md`, `outputs/traces/09_*`, `14_tests.txt`, `outputs/logs/osim.log` |
| 5 Documentation | README, `REPORT.md/.docx`, `screenshots/`, `outputs/traces/` |
