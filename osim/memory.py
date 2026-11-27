"""Memory management: page replacement (FIFO, LRU, OPT, Clock) and
fixed-partition allocation (first/best/worst/next fit)."""
from collections import deque
from dataclasses import dataclass
from typing import List, Optional

from .errors import ValidationError
from .logger import get_logger

log = get_logger("memory")


# ------------------------------ page replacement ------------------------------
@dataclass
class Step:
    page: int
    frames: List[Optional[int]]
    fault: bool
    evicted: Optional[int]


@dataclass
class PageResult:
    algorithm: str
    frames: int
    steps: List[Step]

    @property
    def faults(self):
        return sum(s.fault for s in self.steps)

    @property
    def hits(self):
        return len(self.steps) - self.faults

    @property
    def fault_rate(self):
        return 100.0 * self.faults / len(self.steps)

    @property
    def hit_ratio(self):
        return 100.0 - self.fault_rate


def _simulate(name, refs, nframes, choose_victim, on_hit=None, on_load=None):
    slots: List[Optional[int]] = [None] * nframes
    steps = []
    for t, page in enumerate(refs):
        if page in slots:
            if on_hit:
                on_hit(t, page)
            steps.append(Step(page, list(slots), False, None))
            continue
        evicted = None
        if None in slots:
            idx = slots.index(None)
        else:
            idx = choose_victim(t, slots)
            evicted = slots[idx]
        slots[idx] = page
        if on_load:
            on_load(t, page)
        steps.append(Step(page, list(slots), True, evicted))
    return PageResult(name, nframes, steps)


def fifo(refs, nframes):
    order = deque()
    def victim(t, slots):
        old = order.popleft()
        return slots.index(old)
    return _simulate("FIFO", refs, nframes, victim, on_load=lambda t, p: order.append(p))


def lru(refs, nframes):
    last = {}
    def victim(t, slots):
        return min(range(len(slots)), key=lambda i: last[slots[i]])
    def touch(t, p):
        last[p] = t
    return _simulate("LRU", refs, nframes, victim, on_hit=touch, on_load=touch)


def optimal(refs, nframes):
    def victim(t, slots):
        def next_use(p):
            try:
                return refs.index(p, t + 1)
            except ValueError:
                return float("inf")
        return max(range(len(slots)), key=lambda i: (next_use(slots[i]), -i))
    return _simulate("OPT", refs, nframes, victim)


def clock(refs, nframes):
    """Second-chance / clock: circular scan clearing use bits."""
    use = [0] * nframes
    state = {"hand": 0}
    def victim(t, slots):
        while True:
            h = state["hand"]
            if use[h] == 0:
                state["hand"] = (h + 1) % nframes
                return h
            use[h] = 0
            state["hand"] = (h + 1) % nframes
    # use bits are per slot, so Clock runs its own loop instead of _simulate()
    slots: List[Optional[int]] = [None] * nframes
    steps = []
    for page in refs:
        if page in slots:
            use[slots.index(page)] = 1
            steps.append(Step(page, list(slots), False, None))
            continue
        evicted = None
        if None in slots:
            idx = slots.index(None)
            state["hand"] = (idx + 1) % nframes
        else:
            idx = victim(0, slots)
            evicted = slots[idx]
        slots[idx] = page
        use[idx] = 1
        steps.append(Step(page, list(slots), True, evicted))
    return PageResult("Clock", nframes, steps)


PAGE_ALGOS = {"fifo": fifo, "lru": lru, "opt": optimal, "clock": clock}


def run_page_algorithm(name, refs, nframes):
    key = name.lower()
    if key not in PAGE_ALGOS:
        raise ValidationError(f"unknown page algorithm '{name}' "
                              f"(choose from {', '.join(PAGE_ALGOS)})")
    res = PAGE_ALGOS[key](refs, nframes)
    log.info("%s frames=%d refs=%d faults=%d", res.algorithm, nframes, len(refs), res.faults)
    return res


def fault_curve(refs, algo, max_frames):
    """Page faults for 1..max_frames frames (used for charts and Belady's anomaly)."""
    return [PAGE_ALGOS[algo](refs, f).faults for f in range(1, max_frames + 1)]


# ---------------------------- contiguous allocation ----------------------------
@dataclass
class AllocResult:
    strategy: str
    partitions: List[int]
    sizes: List[int]
    assignment: List[Optional[int]]  # process index -> partition index

    @property
    def internal_fragmentation(self):
        return sum(self.partitions[a] - self.sizes[i]
                   for i, a in enumerate(self.assignment) if a is not None)

    @property
    def free_partitions(self):
        used = {a for a in self.assignment if a is not None}
        return [i for i in range(len(self.partitions)) if i not in used]

    @property
    def unallocated(self):
        return [i for i, a in enumerate(self.assignment) if a is None]

    @property
    def external_fragmentation(self):
        """Free memory that exists in total but cannot host a waiting process."""
        free = sum(self.partitions[i] for i in self.free_partitions)
        waiting = [self.sizes[i] for i in self.unallocated]
        return free if waiting and min(waiting) <= free else 0

    @property
    def utilization(self):
        used = sum(self.sizes[i] for i, a in enumerate(self.assignment) if a is not None)
        return 100.0 * used / sum(self.partitions)


def allocate(strategy, partitions, sizes):
    strategy = strategy.lower()
    if strategy not in ("first", "best", "worst", "next"):
        raise ValidationError(f"unknown allocation strategy '{strategy}'")
    free = [True] * len(partitions)
    assign: List[Optional[int]] = []
    nxt = 0
    for size in sizes:
        cand = [i for i in range(len(partitions)) if free[i] and partitions[i] >= size]
        pick = None
        if cand:
            if strategy == "first":
                pick = cand[0]
            elif strategy == "best":
                pick = min(cand, key=lambda i: (partitions[i] - size, i))
            elif strategy == "worst":
                pick = max(cand, key=lambda i: (partitions[i] - size, -i))
            else:  # next fit: first fit that starts scanning after last placement
                order = list(range(nxt, len(partitions))) + list(range(nxt))
                pick = next(i for i in order if i in cand)
                nxt = (pick + 1) % len(partitions)
        if pick is not None:
            free[pick] = False
        assign.append(pick)
    res = AllocResult(f"{strategy.capitalize()}-fit", list(partitions), list(sizes), assign)
    log.info("%s: %d/%d processes placed, internal frag=%d", res.strategy,
             len(sizes) - len(res.unallocated), len(sizes), res.internal_fragmentation)
    return res


def allocate_all(partitions, sizes):
    return [allocate(s, partitions, sizes) for s in ("first", "best", "worst", "next")]
