"""Deadlock handling: Banker's algorithm (avoidance) and detection."""
from dataclasses import dataclass
from typing import List, Optional

from .errors import ValidationError
from .logger import get_logger
from .models import BankerState

log = get_logger("deadlock")


@dataclass
class SafetyResult:
    safe: bool
    sequence: List[str]
    trace: List[dict]  # one entry per process that could finish


@dataclass
class RequestResult:
    granted: bool
    reason: str
    safety: Optional[SafetyResult] = None


def _le(a, b):
    return all(x <= y for x, y in zip(a, b))


def safety_check(available, allocation, need, pids):
    work = list(available)
    finish = [False] * len(pids)
    seq, trace = [], []
    progress = True
    while progress:
        progress = False
        for i in range(len(pids)):
            if not finish[i] and _le(need[i], work):
                trace.append({"pid": pids[i], "need": list(need[i]), "work_before": list(work)})
                work = [w + a for w, a in zip(work, allocation[i])]
                trace[-1]["work_after"] = list(work)
                finish[i] = True
                seq.append(pids[i])
                progress = True
    return SafetyResult(all(finish), seq, trace)


def banker_safety(state: BankerState):
    if not state.maximum:
        raise ValidationError("banker: 'max' matrix is required for safety analysis")
    res = safety_check(state.available, state.allocation, state.need, state.pids)
    log.info("safety check: %s sequence=%s", "SAFE" if res.safe else "UNSAFE", res.sequence)
    return res


def banker_request(state: BankerState, pid, request):
    if pid not in state.pids:
        raise ValidationError(f"unknown process '{pid}'")
    if len(request) != len(state.available):
        raise ValidationError("request vector has wrong length")
    i = state.pids.index(pid)
    need = state.need
    if not _le(request, need[i]):
        res = RequestResult(False, "denied: request exceeds the process's declared maximum claim")
    elif not _le(request, state.available):
        res = RequestResult(False, "denied: resources not available - process must wait")
    else:  # pretend to allocate, then test safety
        avail = [a - r for a, r in zip(state.available, request)]
        alloc = [row[:] for row in state.allocation]
        alloc[i] = [a + r for a, r in zip(alloc[i], request)]
        nd = [row[:] for row in need]
        nd[i] = [n - r for n, r in zip(nd[i], request)]
        safety = safety_check(avail, alloc, nd, state.pids)
        if safety.safe:
            res = RequestResult(True, "granted: resulting state is safe", safety)
        else:
            res = RequestResult(False, "denied: granting would lead to an UNSAFE state", safety)
    log.info("request %s %s -> %s", pid, request, "GRANTED" if res.granted else "DENIED")
    return res


@dataclass
class DetectionResult:
    deadlocked: List[str]
    finish_order: List[str]

    @property
    def has_deadlock(self):
        return bool(self.deadlocked)


def detect_deadlock(state: BankerState, request):
    """Detection algorithm: like safety check but uses current Request matrix."""
    n = len(state.pids)
    work = list(state.available)
    # a process holding nothing cannot be part of a deadlock
    finish = [all(v == 0 for v in state.allocation[i]) for i in range(n)]
    order = [state.pids[i] for i in range(n) if finish[i]]
    progress = True
    while progress:
        progress = False
        for i in range(n):
            if not finish[i] and _le(request[i], work):
                work = [w + a for w, a in zip(work, state.allocation[i])]
                finish[i] = True
                order.append(state.pids[i])
                progress = True
    dead = [state.pids[i] for i in range(n) if not finish[i]]
    log.info("deadlock detection: %s", f"DEADLOCK {dead}" if dead else "no deadlock")
    return DetectionResult(dead, order)
