"""Depot operating scenario layer (proposal §5).

A benchmark instance is a pure routing problem: identical vans, no break, no dispatch
order.  This module derives a realistic day for one benchmark depot:

* 40-120 orders sampled from the base instance's customers (seeded, reproducible);
* a mixed fleet: 3-6 vehicles, 60-parcel vans plus one 100-parcel van for larger days;
* an 8-hour shift, 0-480, with a 30-minute paid break reserved at the end of the shift
  (``Vehicle.latest_return`` = 450): the vehicle must be back at the depot before it;
* customer time windows 2-4 hours wide around a reference nearest-neighbour schedule;
* total demand at 60 % of the fleet's capacity, so capacity is a real constraint.
* a uniform 5-minute parcel hand-over at every stop (benchmark service times, 10-90 min,
  describe a different business and would cap a van at a handful of deliveries).

The layer is written to SQLite by :mod:`routewise.etl` (depot/customers/orders/vehicles/
distance_matrix rows and one row in ``scenarios``).  Every parameter is fixed by the
seed, so the same command rebuilds the same day.

Run depot rolls:  python -m routewise.depot --method H1 --seeds 7 [C101 ...]
"""

from __future__ import annotations

import argparse
import math
import random
import sqlite3
from dataclasses import replace
from pathlib import Path

from . import b1, config, h1, store
from .instances import Customer, Instance, Vehicle, iter_instances, travel_time

SHIFT_START = 0.0
SHIFT_END = 480.0          # 8-hour shift
BREAK_MINUTES = 30.0       # paid break reserved at the end of the shift
LATEST_RETURN = SHIFT_END - BREAK_MINUTES
MIN_CUSTOMERS = 40
MAX_CUSTOMERS = 120
MIN_FLEET = 3
MAX_FLEET = 6
SMALL_VAN = 60
LARGE_VAN = 100
WINDOW_LENGTHS = (120.0, 180.0, 240.0)
TARGET_DEMAND_SHARE = 0.6
SERVICE_MINUTES = 5.0


def _fleet(n_customers: int) -> tuple[Vehicle, ...]:
    """3-6 vehicles: 60-parcel vans, plus one 100-parcel van for larger days."""
    size = max(MIN_FLEET, min(MAX_FLEET, math.ceil(n_customers / 20)))
    capacities = [SMALL_VAN] * size if size <= MIN_FLEET else [SMALL_VAN] * (size - 1) + [LARGE_VAN]
    return tuple(
        Vehicle(vehicle_id=i, capacity=capacity, shift_start=SHIFT_START,
                shift_end=SHIFT_END, break_minutes=BREAK_MINUTES)
        for i, capacity in enumerate(capacities, start=1)
    )


def _zones(customers: list[Customer], depot: Customer, k: int) -> list[list[Customer]]:
    """Contiguous geographic sectors around the depot, balanced by demand."""
    ordered = sorted(
        customers,
        key=lambda c: (math.atan2(c.y - depot.y, c.x - depot.x), c.customer_id),
    )
    target = sum(c.demand for c in ordered) / max(1, k)
    groups: list[list[Customer]] = []
    current: list[Customer] = []
    demand = 0
    for customer in ordered:
        if current and demand >= target:
            groups.append(current)
            current, demand = [], 0
        current.append(customer)
        demand += customer.demand
    if current:
        groups.append(current)
    while len(groups) > k:
        groups[-2].extend(groups.pop())
    return groups


def _reference_route(depot: Customer, group: list[Customer]) -> list[Customer]:
    """Nearest-neighbour visit order for the reference day (tie-break by customer id)."""
    remaining = list(group)
    order: list[Customer] = []
    prev = depot
    while remaining:
        nxt = min(remaining, key=lambda c: (travel_time(prev, c), c.customer_id))
        order.append(nxt)
        remaining.remove(nxt)
        prev = nxt
    return order


def _return_time(depot: Customer, route: list[Customer]) -> float:
    t, prev = SHIFT_START, depot
    for customer in route:
        t += travel_time(prev, customer) + SERVICE_MINUTES
        prev = customer
    return t + travel_time(prev, depot)


def _arrivals(depot: Customer, route: list[Customer]) -> list[float]:
    """Arrival time at each stop on the reference route (no waiting at windows)."""
    out, t, prev = [], 0.0, depot
    for customer in route:
        t += travel_time(prev, customer)
        out.append(t)
        t += SERVICE_MINUTES
        prev = customer
    return out


def _integer_demands(weights: list[int], total: int) -> list[int]:
    """Scale demands to ``total`` parcels, each at least 1 (largest-remainder rounding)."""
    if total <= 0:
        return [1] * len(weights)
    base = sum(weights)
    exact = [w * total / base for w in weights] if base > 0 else [total / len(weights)] * len(weights)
    floored = [max(1, int(math.floor(x))) for x in exact]
    diff = total - sum(floored)
    order = sorted(range(len(exact)), key=lambda i: (exact[i] - math.floor(exact[i])),
                   reverse=True)
    i = 0
    while diff > 0:
        floored[order[i % len(order)]] += 1
        diff -= 1
        i += 1
    i = 0
    while diff < 0:
        pos = max(range(len(floored)), key=lambda j: (floored[j], -j))
        if floored[pos] <= 1:
            break
        floored[pos] -= 1
        diff += 1
        i += 1
    return floored


def make_depot_instance(base: Instance, seed: int = config.DEPOT_SEED) -> Instance | None:
    """Derive one depot day from a benchmark instance, deterministically from ``seed``."""
    if base.n_customers < MIN_CUSTOMERS:
        return None
    rng = random.Random(f"{seed}:{base.name}")
    n = rng.randint(MIN_CUSTOMERS, min(MAX_CUSTOMERS, base.n_customers))
    chosen = rng.sample(list(base.customers), n)
    depot = Customer(0, base.depot.x, base.depot.y, 0, SHIFT_START, SHIFT_END, 0.0)
    fleet = _fleet(n)
    routes = _zones(chosen, depot, len(fleet))

    # A reference nearest-neighbour tour per zone; drop stops that cannot get back in time.
    reference: list[tuple[list[Customer], list[float]]] = []
    for group in routes:
        ordered = _reference_route(depot, group)
        while ordered and _return_time(depot, ordered) > LATEST_RETURN:
            ordered.pop()
        if ordered:
            reference.append((ordered, _arrivals(depot, ordered)))
    kept = sorted((c for route, _ in reference for c in route), key=lambda c: c.customer_id)
    if not kept:
        return None
    total_capacity = sum(v.capacity for v in fleet)
    target_demand = max(len(kept), round(TARGET_DEMAND_SHARE * total_capacity))
    scaled = _integer_demands([c.demand for c in kept], target_demand)
    new_demands = {c.customer_id: d for c, d in zip(kept, scaled)}
    arrival = {c.customer_id: a for route, arr in reference for c, a in zip(route, arr)}
    windows: dict[int, tuple[float, float]] = {}
    for customer in kept:
        length = rng.choice(WINDOW_LENGTHS)
        latest_start = LATEST_RETURN - length
        ready = arrival[customer.customer_id] - rng.uniform(0.2, 0.7) * length
        ready = round(min(max(ready, 0.0), latest_start), 1)
        windows[customer.customer_id] = (ready, ready + length)

    renumber = {c.customer_id: i for i, c in enumerate(kept, start=1)}
    customers = tuple(
        replace(
            c,
            customer_id=renumber[c.customer_id],
            demand=new_demands[c.customer_id],
            ready_time=windows[c.customer_id][0],
            due_time=windows[c.customer_id][1],
            service_time=SERVICE_MINUTES,
        )
        for c in kept
    )
    return Instance(
        name=f"{base.name}_DEPOT_S{seed}",
        vehicle_count=len(fleet),
        capacity=max(v.capacity for v in fleet),
        depot=depot,
        customers=customers,
        fleet=fleet,
    )


def depot_params(instance: Instance, seed: int) -> dict:
    """Parameters recorded in ``scenarios.params_json`` for reproducibility."""
    return {
        "seed": seed,
        "customers": instance.n_customers,
        "fleet": [{"vehicle_id": v.vehicle_id, "capacity": v.capacity,
                   "shift_start": v.shift_start, "shift_end": v.shift_end,
                   "break_minutes": v.break_minutes} for v in instance.vehicle_specs()],
        "shift_end": SHIFT_END,
        "break_minutes": BREAK_MINUTES,
        "windows_allowed": list(WINDOW_LENGTHS),
        "target_demand_share": TARGET_DEMAND_SHARE,
        "service_minutes": SERVICE_MINUTES,
        "travel": "Euclidean at unit speed",
    }


def run_depot(method: str = "H1", seeds: tuple[int, ...] | None = None,
              budget: float | None = None, only: list[str] | None = None,
              verbose: bool = True, raw_dir: str | Path | None = None,
              db_path: str | Path | None = None) -> list[dict]:
    """Solve depot-layer instances and store plans/runs (runs.scenario_id is filled)."""
    raw_dir = Path(raw_dir or config.DATA_RAW)
    db_path = Path(db_path or config.DB_PATH)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found - run `python -m routewise.etl` first")
    seeds = tuple(seeds or config.DEPOT_SEEDS)
    if method == "S1":
        from .s1 import build_plan as solve_s1

        def solve(instance):
            return solve_s1(instance, budget if budget is not None else 30.0)
    elif method == "H1":
        solve = lambda instance: h1.build_plan(instance, time_budget=budget)
    elif method == "B1":
        solve = b1.build_plan
    else:
        raise ValueError(f"unknown method {method!r}")

    wanted = {name.upper() for name in only} if only else None
    conn = sqlite3.connect(db_path, timeout=60)
    rows: list[dict] = []
    for base in iter_instances(raw_dir / "solomon"):
        if wanted and base.name.upper() not in wanted:
            continue
        for seed in seeds:
            instance = make_depot_instance(base, seed)
            if instance is None:
                continue
            if wanted and instance.name.upper() not in wanted and base.name.upper() not in wanted:
                continue
            row = store.save_result(conn, instance, solve(instance))
            conn.commit()
            rows.append(row)
            if verbose:
                gap = row["gap_to_bks"]
                print(f"{row['instance']:20s} dist {row['distance']:9.2f}  "
                      f"vehicles {row['vehicles']}/{instance.vehicle_count}  "
                      f"on-time {row['on_time_pct']:5.1f}%  violations {row['violations']}",
                      flush=True)
    conn.close()
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the depot scenario layer.")
    parser.add_argument("instances", nargs="*", help="base names or full names; default: all")
    parser.add_argument("--method", choices=("B1", "H1", "S1"), default="H1")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(config.DEPOT_SEEDS))
    parser.add_argument("--budget", type=float, default=None, help="seconds per solve (S1/H1)")
    args = parser.parse_args()
    run_depot(method=args.method, seeds=tuple(args.seeds), budget=args.budget,
              only=args.instances or None)


if __name__ == "__main__":
    main()
