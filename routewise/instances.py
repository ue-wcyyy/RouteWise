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

import math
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
class Vehicle:
    """One vehicle of the fleet (heterogeneous capacity / shift are supported).

    ``shift_end`` is the end of the paid shift. ``break_minutes`` is a reserved rest /
    hand-over block at the end of the shift: the vehicle must be back at the depot by
    ``shift_end - break_minutes`` (the ``latest_return`` property).
    """

    vehicle_id: int
    capacity: int
    shift_start: float
    shift_end: float
    break_minutes: float = 0.0

    @property
    def latest_return(self) -> float:
        return self.shift_end - self.break_minutes


@dataclass(frozen=True)
class Instance:
    name: str
    vehicle_count: int
    capacity: int
    depot: Customer
    customers: tuple[Customer, ...]
    fleet: tuple[Vehicle, ...] = ()

    @property
    def n_customers(self) -> int:
        return len(self.customers)

    def by_id(self) -> dict[int, Customer]:
        return {c.customer_id: c for c in self.customers}

    def vehicle_specs(self) -> tuple[Vehicle, ...]:
        """Return the fleet. A benchmark instance without ``fleet`` is homogeneous."""
        if self.fleet:
            return self.fleet
        return tuple(
            Vehicle(i, self.capacity, self.depot.ready_time, self.depot.due_time)
            for i in range(1, self.vehicle_count + 1)
        )

    def vehicle_spec(self, vehicle_id: int) -> Vehicle | None:
        return next((v for v in self.vehicle_specs() if v.vehicle_id == vehicle_id), None)


def _numbers(line: str) -> list[float]:
    """Return the numeric tokens of a line, or [] if the line is not pure numeric."""
    out: list[float] = []
    for token in line.split():
        try:
            out.append(float(token))
        except ValueError:
            return []
    return out


def parse_text(text: str, name: str) -> Instance:
    """Parse the text of one benchmark file (Solomon layout)."""
    vehicle_count: int | None = None
    capacity: int | None = None
    customers: list[Customer] = []
    section: str | None = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith("VEHICLE"):
            section = "vehicle"
            continue
        if upper.startswith("CUSTOMER"):
            section = "customer"
            continue
        if upper.startswith("NUMBER") or upper.startswith("CUST NO"):
            continue
        nums = _numbers(line)
        if not nums:
            continue
        if section == "vehicle" and len(nums) >= 2 and vehicle_count is None:
            vehicle_count = int(nums[0])
            capacity = int(nums[1])
        elif section == "customer" and len(nums) >= 7:
            customers.append(
                Customer(
                    customer_id=int(nums[0]),
                    x=nums[1],
                    y=nums[2],
                    demand=int(round(nums[3])),
                    ready_time=nums[4],
                    due_time=nums[5],
                    service_time=nums[6],
                )
            )

    if vehicle_count is None or capacity is None:
        raise ValueError(f"{name}: vehicle count / capacity not found")
    if not customers:
        raise ValueError(f"{name}: no customer rows found")
    depot = next((c for c in customers if c.customer_id == 0), None)
    if depot is None:
        raise ValueError(f"{name}: depot row (customer 0) missing")
    rest = tuple(c for c in customers if c.customer_id != 0)
    return Instance(
        name=name,
        vehicle_count=vehicle_count,
        capacity=capacity,
        depot=depot,
        customers=rest,
    )


def parse_instance(path: str | Path) -> Instance:
    """Read one benchmark file and return an :class:`Instance`."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_text(text, name=path.stem.upper())


def travel_time(a: Customer, b: Customer) -> float:
    """Euclidean distance between two nodes (equals travel time at unit speed)."""
    dx = a.x - b.x
    dy = a.y - b.y
    return (dx * dx + dy * dy) ** 0.5


def iter_instances(folder: str | Path) -> Iterator[Instance]:
    """Yield every ``*.txt`` instance in a folder (recursively)."""
    for path in sorted(Path(folder).rglob("*.txt")):
        yield parse_instance(path)
