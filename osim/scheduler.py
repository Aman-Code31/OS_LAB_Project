"""CPU scheduling: FCFS, SJF, SRTF, Priority (NP + preemptive), Round Robin.

Every algorithm returns a ScheduleResult holding the Gantt chart, per-process
metrics and aggregate measures, so all algorithms can be compared uniformly.
Conventions: lower priority number = higher priority; ties break by arrival
then input order; a running process keeps the CPU on a preemptive tie.
"""
from collections import deque
from dataclasses import dataclass
from typing import List, Tuple

from .errors import ValidationError
from .logger import get_logger
from .models import Process

log = get_logger("scheduler")
IDLE = "IDLE"


@dataclass
class ProcMetrics:
    pid: str
    arrival: int
    burst: int
    priority: int
    start: int
    completion: int

    @property
    def turnaround(self):
        return self.completion - self.arrival

    @property
    def waiting(self):
        return self.turnaround - self.burst

    @property
    def response(self):
        return self.start - self.arrival


@dataclass
class ScheduleResult:
    algorithm: str
    gantt: List[Tuple[str, int, int]]
    metrics: List[ProcMetrics]

    @property
    def span(self):
        return max(m.completion for m in self.metrics) - min(m.arrival for m in self.metrics)

    def _avg(self, attr):
        return sum(getattr(m, attr) for m in self.metrics) / len(self.metrics)

    avg_waiting = property(lambda s: s._avg("waiting"))
    avg_turnaround = property(lambda s: s._avg("turnaround"))
    avg_response = property(lambda s: s._avg("response"))

    @property
    def cpu_utilization(self):  # percent of the span the CPU was busy
        busy = sum(e - s for p, s, e in self.gantt if p != IDLE)
        return 100.0 * busy / self.span if self.span else 100.0

    @property
    def throughput(self):  # processes per time unit
        return len(self.metrics) / self.span if self.span else float(len(self.metrics))

    @property
    def context_switches(self):  # pid changes between consecutive busy slices
        sw, prev = 0, None
        for p, _, _ in self.gantt:
            if p == IDLE:
                continue
            if prev is not None and p != prev:
                sw += 1
            prev = p
        return sw

    def summary_row(self):
        return [self.algorithm, f"{self.avg_waiting:.2f}", f"{self.avg_turnaround:.2f}",
                f"{self.avg_response:.2f}", f"{self.cpu_utilization:.1f}%",
                f"{self.throughput:.3f}", self.context_switches]


def _add(gantt, pid, s, e):
    """Append a slice, merging with the previous one if same pid and contiguous."""
    if e <= s:
        return
    if gantt and gantt[-1][0] == pid and gantt[-1][2] == s:
        gantt[-1] = (pid, gantt[-1][1], e)
    else:
        gantt.append((pid, s, e))


def _finish(name, procs, gantt, first, done):
    metrics = [ProcMetrics(p.pid, p.arrival, p.burst, p.priority, first[i], done[i])
               for i, p in enumerate(procs)]
    res = ScheduleResult(name, gantt, metrics)
    log.info("%s: %d processes, avgWT=%.2f avgTAT=%.2f", name, len(procs),
             res.avg_waiting, res.avg_turnaround)
    return res


def _non_preemptive(name, procs, key):
    n, t = len(procs), 0
    first, done, gantt, finished = [0] * n, [0] * n, [], [False] * n
    for _ in range(n):
        ready = [i for i in range(n) if not finished[i] and procs[i].arrival <= t]
        if not ready:
            nxt = min(procs[i].arrival for i in range(n) if not finished[i])
            _add(gantt, IDLE, t, nxt)
            t = nxt
            ready = [i for i in range(n) if not finished[i] and procs[i].arrival <= t]
        k = min(ready, key=lambda i: key(procs[i]) + (procs[i].arrival, i))
        first[k] = t
        _add(gantt, procs[k].pid, t, t + procs[k].burst)
        t += procs[k].burst
        done[k], finished[k] = t, True
    return _finish(name, procs, gantt, first, done)


def _preemptive(name, procs, key):
    n, t = len(procs), 0
    rem = [p.burst for p in procs]
    first, done, gantt = [-1] * n, [0] * n, []
    cur = None
    while any(r > 0 for r in rem):
        ready = [i for i in range(n) if rem[i] > 0 and procs[i].arrival <= t]
        if not ready:
            nxt = min(procs[i].arrival for i in range(n) if rem[i] > 0)
            _add(gantt, IDLE, t, nxt)
            t = nxt
            continue
        k = min(ready, key=lambda i: (key(procs[i], rem[i]), 0 if i == cur else 1,
                                      procs[i].arrival, i))
        if first[k] < 0:
            first[k] = t
        future = [p.arrival for p in procs if p.arrival > t]
        run = min(rem[k], (min(future) - t) if future else rem[k])
        _add(gantt, procs[k].pid, t, t + run)
        t += run
        rem[k] -= run
        cur = k
        if rem[k] == 0:
            done[k] = t
    return _finish(name, procs, gantt, first, done)


def fcfs(procs, quantum=None):
    return _non_preemptive("FCFS", procs, lambda p: ())


def sjf(procs, quantum=None):
    return _non_preemptive("SJF", procs, lambda p: (p.burst,))


def priority_np(procs, quantum=None):
    return _non_preemptive("Priority-NP", procs, lambda p: (p.priority,))


def srtf(procs, quantum=None):
    return _preemptive("SRTF", procs, lambda p, r: r)


def priority_p(procs, quantum=None):
    return _preemptive("Priority-P", procs, lambda p, r: p.priority)


def round_robin(procs, quantum=4):
    if not isinstance(quantum, int) or quantum < 1:
        raise ValidationError("round robin needs an integer time quantum >= 1")
    order = sorted(range(len(procs)), key=lambda i: (procs[i].arrival, i))
    n, t, ptr = len(procs), 0, 0
    rem = [p.burst for p in procs]
    first, done, gantt, q = [-1] * n, [0] * n, [], deque()
    completed = 0
    while completed < n:
        while ptr < n and procs[order[ptr]].arrival <= t:
            q.append(order[ptr]); ptr += 1
        if not q:
            nxt = procs[order[ptr]].arrival
            _add(gantt, IDLE, t, nxt)
            t = nxt
            continue
        k = q.popleft()
        if first[k] < 0:
            first[k] = t
        run = min(quantum, rem[k])
        _add(gantt, procs[k].pid, t, t + run)
        t += run
        rem[k] -= run
        while ptr < n and procs[order[ptr]].arrival <= t:  # arrivals queue before requeue
            q.append(order[ptr]); ptr += 1
        if rem[k] > 0:
            q.append(k)
        else:
            done[k] = t
            completed += 1
    return _finish(f"RR(q={quantum})", procs, gantt, first, done)


ALGORITHMS = {"fcfs": fcfs, "sjf": sjf, "srtf": srtf, "priority": priority_np,
              "priority-p": priority_p, "rr": round_robin}


def run_algorithm(name, procs, quantum=4):
    key = name.lower()
    if key not in ALGORITHMS:
        raise ValidationError(f"unknown scheduling algorithm '{name}' "
                              f"(choose from {', '.join(ALGORITHMS)})")
    if not procs:
        raise ValidationError("no processes to schedule")
    return ALGORITHMS[key](procs, quantum)


def run_all(procs, quantum=4):
    return [run_algorithm(a, procs, quantum) for a in ALGORITHMS]
