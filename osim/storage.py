"""Disk scheduling: FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK."""
from dataclasses import dataclass
from typing import List

from .errors import ValidationError
from .logger import get_logger

log = get_logger("storage")


@dataclass
class DiskResult:
    algorithm: str
    path: List[int]          # every cylinder the head visits, starting at the head
    requests: int
    jump_legs: List[int]     # indices i where path[i]->path[i+1] is a return jump

    def movement(self, count_jump=True):
        total = 0
        for i in range(len(self.path) - 1):
            if not count_jump and i in self.jump_legs:
                continue
            total += abs(self.path[i + 1] - self.path[i])
        return total

    @property
    def total_movement(self):
        return self.movement(True)

    @property
    def avg_seek(self):
        return self.total_movement / self.requests


def _split(head, reqs):
    up = sorted(r for r in reqs if r >= head)
    down = sorted((r for r in reqs if r < head), reverse=True)
    return up, down


def fcfs(head, reqs, size, direction):
    return DiskResult("FCFS", [head] + list(reqs), len(reqs), [])


def sstf(head, reqs, size, direction):
    pending, path, cur = list(reqs), [head], head
    while pending:
        nxt = min(pending, key=lambda r: (abs(r - cur), r))
        pending.remove(nxt)
        path.append(nxt)
        cur = nxt
    return DiskResult("SSTF", path, len(reqs), [])


def scan(head, reqs, size, direction):
    up, down = _split(head, reqs)
    if direction == "up":
        path = [head] + up + [size - 1] + down
    else:
        path = [head] + down + [0] + up
    return DiskResult("SCAN", _dedupe(path), len(reqs), [])


def cscan(head, reqs, size, direction):
    up, down = _split(head, reqs)
    if direction == "up":
        path, jumps = [head] + up + [size - 1], []
        if down:
            jumps.append(len(path) - 1)
            path += [0] + sorted(down)
    else:
        lower = sorted(down)[::-1]
        path, jumps = [head] + lower + [0], []
        if up:
            jumps.append(len(path) - 1)
            path += [size - 1] + sorted(up, reverse=True)
    return DiskResult("C-SCAN", path, len(reqs), jumps)


def look(head, reqs, size, direction):
    up, down = _split(head, reqs)
    path = [head] + (up + down if direction == "up" else down + up)
    return DiskResult("LOOK", path, len(reqs), [])


def clook(head, reqs, size, direction):
    up, down = _split(head, reqs)
    if direction == "up":
        path, jumps = [head] + up, []
        if down:
            jumps.append(len(path) - 1)
            path += sorted(down)
    else:
        path, jumps = [head] + down, []
        if up:
            jumps.append(len(path) - 1)
            path += sorted(up, reverse=True)
    return DiskResult("C-LOOK", path, len(reqs), jumps)


def _dedupe(path):
    """Collapse zero-length repeats (e.g. head already at the disk edge)."""
    out = [path[0]]
    for p in path[1:]:
        if p != out[-1]:
            out.append(p)
    return out


DISK_ALGOS = {"fcfs": fcfs, "sstf": sstf, "scan": scan, "cscan": cscan,
              "look": look, "clook": clook}


def run_disk_algorithm(name, head, reqs, size, direction="up"):
    key = name.lower().replace("-", "")
    if key not in DISK_ALGOS:
        raise ValidationError(f"unknown disk algorithm '{name}' "
                              f"(choose from {', '.join(DISK_ALGOS)})")
    res = DISK_ALGOS[key](head, reqs, size, direction)
    log.info("%s head=%d requests=%d movement=%d", res.algorithm, head, len(reqs),
             res.total_movement)
    return res


def run_all(head, reqs, size, direction="up"):
    return [run_disk_algorithm(a, head, reqs, size, direction) for a in DISK_ALGOS]
