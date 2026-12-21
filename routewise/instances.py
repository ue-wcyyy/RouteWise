"""Parsing for the VRPTW benchmark files (Solomon and Gehring & Homberger).

Both families use the same core layout:

    <number of vehicles> <capacity>

    CUSTOMER
    XCOORD  YCOORD  DEMAND  READYTIME  DUETIME  SERVICETIME
    0       0       0       0          ...      0          <- depot
    1       20      0       ...

Time is in the benchmark's own units (minutes), travel time equals Euclidean distance.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Customer:
    customer_id: int
    x: float
    y: float
    demand: int
    ready_time: float
    due_time: float
    service_time: float


@dataclass(frozen=True)
class Instance:
    name: str
    vehicle_count: int
    capacity: int
    depot: Customer
    customers: tuple[Customer, ...]


def parse_instance(path: str | Path) -> Instance:
    """Read one benchmark file and return an :class:`Instance`."""
    raise NotImplementedError("Week 1 task — see docs/planning/sprint_plan.md")


def travel_time(a: Customer, b: Customer) -> float:
    """Euclidean distance between two nodes (equals travel time at unit speed)."""
    dx = a.x - b.x
    dy = a.y - b.y
    return (dx * dx + dy * dy) ** 0.5


def iter_instances(folder: str | Path) -> Iterator[Instance]:
    """Yield every ``*.txt`` instance in a folder."""
    for path in sorted(Path(folder).glob("*.txt")):
        yield parse_instance(path)
