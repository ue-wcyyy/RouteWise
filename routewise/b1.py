"""B1 — today's practice rebuilt: zone-first assignment + nearest-neighbour sequencing.

This is the yardstick for every gain. It is deterministic: the same instance always produces
the same plan, with no randomness.

Zone rule (the benchmark has no postcode column): customers are sorted by their bearing around
the depot and cut into contiguous sectors of roughly equal demand, each capped by vehicle
capacity. That reproduces "group by postcode zone" without inventing data.

Sequencing rule: from the depot, always go to the nearest unvisited customer whose time window
can still be met; if no remaining customer is reachable in time, take the nearest one anyway —
a late stop, as the current process produces.
"""

from __future__ import annotations

import math
import sqlite3
import time
from pathlib import Path

from . import config, metrics
from .instances import Instance, iter_instances, travel_time
from .plan import Plan, Route
from .store import save_result


def _zones(instance: Instance, capacity: int | None = None) -> list[list]:
    """Contiguous angular sectors with roughly equal demand, each within capacity."""
    depot = instance.depot
    capacity = instance.capacity if capacity is None else capacity
    customers = sorted(
        instance.customers,
        key=lambda c: (math.atan2(c.y - depot.y, c.x - depot.x), c.customer_id),
    )
    if not customers:
        return []
    target = sum(c.demand for c in customers) / max(
        1, min(len(instance.vehicle_specs()), len(customers)))
    zones: list[list] = []
    current: list = []
    demand = 0
    for customer in customers:
        if current and (demand >= target or demand + customer.demand > capacity):
            zones.append(current)
            current = []
            demand = 0
        current.append(customer)
        demand += customer.demand
    if current:
        zones.append(current)
    return zones


def _sequence(instance: Instance, customers, start_time: float | None = None) -> list[int]:
    """Nearest-neighbour visit order, preferring customers whose window can still be met."""
    depot = instance.depot
    remaining = list(customers)
    order: list[int] = []
    t = depot.ready_time if start_time is None else start_time
    prev = depot
    while remaining:
        feasible = []
        for customer in remaining:
            arrival = t + travel_time(prev, customer)
            start = max(arrival, customer.ready_time)
            if start <= customer.due_time + 1e-9:
                feasible.append((travel_time(prev, customer), customer.customer_id, customer))
        if feasible:
            feasible.sort(key=lambda x: (x[0], x[1]))
            chosen = feasible[0][2]
        else:
            chosen = min(remaining, key=lambda c: (travel_time(prev, c), c.customer_id))
        arrival = t + travel_time(prev, chosen)
        start = max(arrival, chosen.ready_time)
        t = start + chosen.service_time
        prev = chosen
        remaining.remove(chosen)
        order.append(chosen.customer_id)
    return order


def build_plan(instance: Instance) -> Plan:
    """Reproduce current practice: assign by zone, sequence by nearest neighbour."""
    started = time.perf_counter()
    specs = instance.vehicle_specs()
    # Mixed fleets are treated conservatively: zones are capped by the smallest van so
    # every zone can be served by any vehicle. S1 uses the per-vehicle capacities in full.
    min_capacity = min((v.capacity for v in specs), default=instance.capacity)
    zones = _zones(instance, min_capacity)
    routes = [
        Route(
            vehicle_id=specs[i].vehicle_id if i < len(specs) else i + 1,
            customers=_sequence(
                instance, zone, specs[i].shift_start if i < len(specs) else None),
        )
        for i, zone in enumerate(zones)
    ]
    plan = Plan(instance=instance.name, method="B1", routes=routes)
    plan.total_distance = metrics.total_distance(instance, plan)
    plan.runtime_s = time.perf_counter() - started
    return plan


def run_baseline(db_path: str | Path | None = None, raw_dir: str | Path | None = None,
                 verbose: bool = True) -> list[dict]:
    """Run B1 over every raw Solomon instance, validate it and store plans in SQLite."""
    db_path = Path(db_path or config.DB_PATH)
    raw_dir = Path(raw_dir or config.DATA_RAW)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found - run `python -m routewise.etl` first")
    conn = sqlite3.connect(db_path)
    rows: list[dict] = []
    for instance in iter_instances(raw_dir / "solomon"):
        row = save_result(conn, instance, build_plan(instance))
        gap = row["gap_to_bks"]
        rows.append(row)
        if verbose:
            print(f"{instance.name:8s} dist {row['distance']:9.2f}  vehicles "
                  f"{row['vehicles']:2d}  on-time {row['on_time_pct']:5.1f}%  "
                  f"gap {gap * 100 if gap is not None else float('nan'):6.2f}%  "
                  f"violations {row['violations']}")
    conn.commit()
    conn.close()
    return rows


if __name__ == "__main__":
    run_baseline()
