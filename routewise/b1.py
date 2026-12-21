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
from datetime import datetime, timezone
from pathlib import Path

from . import config, metrics
from .instances import Instance, iter_instances, travel_time
from .plan import Plan, Route
from .validator import validate


def _zones(instance: Instance) -> list[list]:
    """Contiguous angular sectors with roughly equal demand, each within capacity."""
    depot = instance.depot
    customers = sorted(
        instance.customers,
        key=lambda c: (math.atan2(c.y - depot.y, c.x - depot.x), c.customer_id),
    )
    if not customers:
        return []
    target = sum(c.demand for c in customers) / max(1, min(instance.vehicle_count, len(customers)))
    zones: list[list] = []
    current: list = []
    demand = 0
    for customer in customers:
        if current and (demand >= target or demand + customer.demand > instance.capacity):
            zones.append(current)
            current = []
            demand = 0
        current.append(customer)
        demand += customer.demand
    if current:
        zones.append(current)
    return zones


def _sequence(instance: Instance, customers) -> list[int]:
    """Nearest-neighbour visit order, preferring customers whose window can still be met."""
    depot = instance.depot
    remaining = list(customers)
    order: list[int] = []
    t = depot.ready_time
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
    routes = [
        Route(vehicle_id=i + 1, customers=_sequence(instance, zone))
        for i, zone in enumerate(_zones(instance))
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
    bks = dict(conn.execute("SELECT instance, distance FROM best_known"))
    rows: list[dict] = []
    for instance in iter_instances(raw_dir / "solomon"):
        plan = build_plan(instance)
        violations = validate(instance, plan)
        result = metrics.evaluate(instance, plan)
        gap = (metrics.gap_to_best_known(result["distance"], bks[instance.name])
               if instance.name in bks else None)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        plan_id = f"B1-{instance.name}"
        conn.execute("DELETE FROM plan_stops WHERE plan_id=?", (plan_id,))
        conn.execute("DELETE FROM plans WHERE plan_id=?", (plan_id,))
        conn.execute(
            "INSERT INTO plans (plan_id, instance, method, seed, time_budget, feasible, "
            "total_distance, vehicles_used, late_minutes, on_time_pct, runtime_s, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (plan_id, instance.name, "B1", None, None, 0 if violations else 1,
             result["distance"], result["vehicles_used"], result["late_minutes"],
             result["on_time_pct"], plan.runtime_s, now),
        )
        stops = []
        for route in plan.routes:
            arrivals, departures, loads, _ = metrics.route_schedule(instance, route)
            for seq, (cid, arr, dep, load) in enumerate(
                zip(route.customers, arrivals, departures, loads), start=1
            ):
                stops.append((plan_id, route.vehicle_id, seq, cid, arr, dep, load))
        conn.executemany(
            "INSERT INTO plan_stops (plan_id, route_id, seq, customer_id, arrival, departure, load_after) "
            "VALUES (?,?,?,?,?,?,?)",
            stops,
        )
        conn.execute(
            "INSERT INTO runs (instance, method, seed, time_budget, runtime_s, distance, vehicles, "
            "gap_to_bks, validator_ok, scenario_id, executed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (instance.name, "B1", None, None, plan.runtime_s, result["distance"],
             result["vehicles_used"], gap, 0 if violations else 1, None, now),
        )
        rows.append({
            "instance": instance.name,
            "distance": result["distance"],
            "vehicles": result["vehicles_used"],
            "on_time_pct": result["on_time_pct"],
            "late_minutes": result["late_minutes"],
            "gap_to_bks": gap,
            "violations": len(violations),
        })
        if verbose:
            print(f"{instance.name:8s} dist {result['distance']:9.2f}  vehicles "
                  f"{result['vehicles_used']:2d}  on-time {result['on_time_pct']:5.1f}%  "
                  f"gap {gap * 100 if gap is not None else float('nan'):6.2f}%  "
                  f"violations {len(violations)}")
    conn.commit()
    conn.close()
    return rows


if __name__ == "__main__":
    run_baseline()
