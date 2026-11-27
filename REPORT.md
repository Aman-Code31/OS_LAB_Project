---
title: "OSim - Operating System Resource Management Simulator"
subtitle: "OS Laboratory Capstone Project - Semester 5"
---

# 1. Problem and objective

Operating systems must share scarce resources - CPU time, memory frames, resource
instances and disk bandwidth - among competing processes. Each resource has several
classic management algorithms whose behaviour is hard to compare on paper. **OSim** is a
single integrated simulator that implements those algorithms, runs them on common
datasets, and reports comparable performance measures, so the trade-offs can be
observed rather than memorised.

**Scope:** CPU scheduling, memory management, deadlock handling, storage (disk)
scheduling, plus a reporting/analysis layer, a Bash integration layer and a test suite.

# 2. Architecture and workflow

```
            ./run.sh  (Bash front-end: env check, dispatcher, tests)
                |
            main.py  (CLI)  ----  osim/app.py (interactive menu)
                |                      |
   +------------+-----------+----------+-------------+
   | scheduler  |  memory   | deadlock |   storage   |   <- Phase-2 modules
   +------------+-----------+----------+-------------+
        |  validation.py (input checks)   logger.py (activity log)
        v
   reporting.py (tables, Gantt, CSV, charts)  <-  analysis.py (datasets, comparison, observations)
        |
   outputs/{traces,charts,reports,logs}          bridge.py <-> scripts/{sysinfo,log_summary,demo}.sh
```

**Workflow:** JSON/console input -> `validation.py` -> algorithm returns a *result
object* (Gantt + per-process metrics, page-fault steps, allocation map, safety trace,
head path) -> `reporting.py` renders tables/charts -> `logger.py` records the activity.
All modules share the same validation, error classes, logging and reporting code.

**Data design.** `Process(pid, arrival, burst, priority)` and `BankerState(pids,
resources, available, allocation, maximum)` are dataclasses. Results are dataclasses with
computed properties (e.g. `avg_waiting`, `fault_rate`, `total_movement`), so every
algorithm is compared through the same interface.

**Implementation plan (phases):** (1) design + data formats, (2) four modules + menu +
Bash bridge, (3) analysis datasets, tables, charts, (4) validation, exception handling,
logging, 74 tests, (5) traces, screenshots, documentation.

# 3. Modules and key design decisions

| Module | Implemented | Notes |
|---|---|---|
| Scheduling | FCFS, SJF, SRTF, Priority-NP, Priority-P, RR | event-driven (jumps between arrivals), idle gaps recorded, ties keep the running process |
| Memory | FIFO, LRU, OPT, Clock; first/best/worst/next fit | slot-based frame table; Belady scan; internal/external fragmentation |
| Deadlock | Banker's safety and request, detection | request is tried on a copy, state is never mutated; full step trace |
| Storage | FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK | return jumps counted; both directions supported |
| Bash | `sysinfo.sh`, `log_summary.sh`, `demo.sh`, `run.sh` | live host data becomes a scheduling workload; awk log analysis |

# 4. Results and analysis

All figures come from `./run.sh all` (`outputs/reports/analysis_tables.txt`). Datasets:
a textbook mix (6 processes), a *convoy* case (one 50-unit job plus eight short jobs), and a
seeded random set of 20 processes; for memory a textbook string, a uniform-random and a
high-locality string (200 references each); for disk a textbook queue, 50 random and 50
clustered requests. Random data uses fixed seeds, so results are reproducible.

## 4.1 CPU scheduling (RR quantum = 4)

| Dataset / metric | FCFS | SJF | SRTF | Prio-NP | Prio-P | RR |
|---|---|---|---|---|---|---|
| Textbook - avg waiting | 10.50 | 7.83 | **5.83** | 10.00 | 8.67 | 12.50 |
| Textbook - avg response | 10.50 | 7.83 | **3.17** | 10.00 | 6.67 | 6.50 |
| Convoy - avg waiting | 50.00 | 48.67 | **8.11** | 50.89 | 10.11 | 13.67 |
| Random-20 - avg waiting | 42.80 | 29.45 | **27.40** | 42.30 | 42.35 | 52.45 |
| Random-20 - context switches | 19 | 19 | 21 | 19 | 22 | 40 |

![Average waiting time](outputs/charts/sched_avg_waiting.png){width=85%}

![Gantt charts, textbook mix](outputs/charts/sched_gantt_textbook.png){width=85%}

**Observations.**

* SRTF gives the lowest waiting time on every dataset (it is provably optimal for
  average waiting time), at the cost of a few more context switches than FCFS/SJF.
* The **convoy effect** is clear: FCFS makes the eight short jobs wait behind the 50-unit
  job (average wait 50.0 vs 8.11 under SRTF). Non-preemptive SJF cannot fix it when the long job
  starts first.
* Round Robin has the *worst* waiting time on the random set (52.45) but one of the best
  *response* times (23.95 vs 42.80 for FCFS): it favours interactivity, not throughput.
* Round-Robin quantum sweep (Random-20): going from quantum 1 to 10 reduces context
  switches from 130 to 24 but increases average response from 7.05 to 37.10. A small quantum
  means more overhead; a large one makes RR behave like FCFS.

![RR quantum vs waiting/response](outputs/charts/sched_rr_quantum_time.png){width=70%}

## 4.2 Memory management

Page faults with **4 frames**:

| Reference string | FIFO | LRU | Clock | OPT |
|---|---|---|---|---|
| Textbook (20 refs) | 10 | 8 | 9 | 8 |
| High locality (200) | 72 | 68 | 70 | **43** |
| Uniform random (200) | 159 | 161 | 159 | **114** |

![Page faults vs frames, high locality](outputs/charts/mem_faults_high_locality.png){width=70%}

* OPT is a lower bound (it needs the future, so it is only a yardstick). LRU and Clock
  approximate it when references show locality, and Clock is a cheap approximation of LRU.
* With **no locality** (uniform random) LRU gives no advantage over FIFO (161 vs 159) - recency
  carries no information.
* **Belady's anomaly:** for 1,2,3,4,1,2,5,1,2,3,4,5 FIFO faults rise from 9 (3 frames) to
  10 (4 frames); LRU never increases because it is a stack algorithm.

![Belady's anomaly](outputs/charts/mem_belady.png){width=60%}

Partition allocation (textbook: partitions 100/500/200/300/600 KB, processes
212/417/112/426 KB): best-fit placed all four processes (68.6 % utilisation); first-fit and
worst-fit both failed to place the 426 KB process. On the larger mix best-fit reached 83.3 %
utilisation versus 57.3 % (first), 46.4 % (next) and 30.2 % (worst), and worst-fit also produced
250 units of external fragmentation.

## 4.3 Deadlock handling

* Banker's algorithm on the classic 5-process / 3-resource state: **SAFE**, sequence
  `<P1, P3, P4, P0, P2>`.
* Requests: P1 (1,0,2) **granted**; P4 (3,3,0) **denied - would be unsafe** even though the
  resources are available; P2 (6,0,0) **denied - must wait**; P0 (8,0,0) **denied - exceeds
  maximum claim**.
* Detection: with P2 requesting nothing there is no deadlock; when P2 requests one more unit
  of C, processes **P1, P2, P3, P4** are deadlocked (P0 can still finish).
* Lesson: avoidance needs advance maximum-claim information and conservative decisions;
  detection needs none but must run periodically and then needs a recovery policy.

## 4.4 Storage (disk scheduling)

Total head movement in cylinders (disk = 200, direction up):

| Dataset | FCFS | SSTF | SCAN | C-SCAN | LOOK | C-LOOK |
|---|---|---|---|---|---|---|
| Textbook (8 req, head 53) | 640 | **236** | 331 | 382 | 299 | 322 |
| Random-50 (head 100) | 3101 | **295** | 295 | 381 | 295 | 375 |
| Clustered-50 (head 100) | 1250 | **249** | 285 | 396 | **249** | 334 |

![Total head movement](outputs/charts/disk_total_movement.png){width=75%}

* FCFS moves the head 2.7x (textbook) to 10.5x (random) more than the best algorithm.
* SSTF is shortest here but can **starve** far-away requests (not visible in a fixed batch);
  the elevator family (SCAN/LOOK) gives bounded waiting. LOOK/C-LOOK are never worse than
  SCAN/C-SCAN (they tie only when a request sits on the edge), because they do not travel to the disk edge. C-variants give more uniform waiting
  time at the price of the return jump.

# 5. Testing and reliability

* **74 automated tests** (`./run.sh test`, all passing): 42 valid-input, 12 boundary and
  20 invalid-input cases (`TEST_CASES.md`). Expected values are standard textbook answers
  worked independently (e.g. FCFS waiting 17.0 for 24/3/3; FIFO/LRU/OPT = 15/12/9 faults; disk
  FCFS = 640), plus invariant tests (busy time equals total burst; OPT <= all others).
* **Validation:** every input path goes through `validation.py`: type checks (bool and
  fractional numbers rejected), ranges, duplicates, matrix dimensions, allocation <= max, head and
  requests inside the disk, size caps.
* **Exception handling:** custom exception hierarchy; the CLI prints one-line errors and
  returns exit code 2 (no tracebacks); unexpected exceptions are logged with a stack trace and
  return 1; the menu retries bad input and exits cleanly on EOF/Ctrl-C; Bash failures
  (missing script, timeout, bad JSON) become `BridgeError`; charts degrade gracefully if
  matplotlib is missing.
* **Logging:** `outputs/logs/osim.log` records commands, every algorithm run with its
  key result, warnings for rejected input and errors; summarised by `scripts/log_summary.sh`.
* **A bug the tests found:** `--frames 0` was silently replaced by the default (Python's
  `0 or default`); fixed to test `is not None`, with a regression test (TC64).

# 6. Limitations and future work

Deterministic simulation (no real I/O); single CPU; fixed partitions only (no paging
tables or buddy allocator); SSTF starvation is discussed but not simulated; the live-process
workload is a synthetic mapping. Possible extensions: multi-level feedback queue, segmentation/TLB,
file-allocation methods (contiguous/linked/indexed), interactive chart dashboard.

# 7. Conclusion

OSim demonstrates the classic trade-offs quantitatively: SRTF minimises waiting but
needs burst prediction; RR trades waiting time for responsiveness; LRU/Clock exploit
locality while FIFO can exhibit Belady's anomaly; Banker's algorithm prevents deadlock
by refusing unsafe grants; elevator disk algorithms bound seek cost and waiting. The
shared architecture, validation, logging and reporting make it one cohesive, tested system.

*How to run and evidence map: see `README.md`.*
