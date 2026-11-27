"""Shared data structures used across modules."""
from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class Process:
    pid: str
    arrival: int
    burst: int
    priority: int = 0  # lower number = higher priority


@dataclass
class BankerState:
    pids: List[str]
    resources: List[str]
    available: List[int]
    allocation: List[List[int]]
    maximum: List[List[int]]

    @property
    def need(self):
        return [[m - a for m, a in zip(mr, ar)]
                for mr, ar in zip(self.maximum, self.allocation)]
