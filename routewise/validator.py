"""Independent feasibility checker.

This module must never import a solver. It re-derives feasibility from the instance data and a
plan: one visit per customer, vehicle capacity, customer time windows, shift length and return to
the depot. The result is a list of violations — an empty list means the plan is feasible.
"""

from __future__ import annotations

from dataclasses import dataclass

from .instances import Instance, travel_time
from .plan import Plan


@dataclass(frozen=True)
class Violation:
    """One reason a plan is not feasible."""

    kind: str          # capacity | time_window | shift_end | duplicate | missing | unknown | fleet
    route_id: int | None
    customer_id: int | None
    detail: str


def validate(instance: Instance, plan: Plan) -> list[Violation]:
    """Return all violations found in ``plan``; empty list = feasible.

    The rules follow the proposal: one visit per customer, vehicle capacity, customer
    time windows, the depot horizon (shift end), return to the depot, and no more routes
    than vehicles available.
    """
    depot = instance.depot
    by_id = instance.by_id()
    violations: list[Violation] = []
    seen: dict[int, int] = {}

    for route in plan.routes:
        for cid in route.customers:
            if cid == depot.customer_id:
                violations.append(Violation("unknown", route.vehicle_id, cid, "depot listed as a stop"))
                continue
            if cid not in by_id:
                violations.append(Violation("unknown", route.vehicle_id, cid, "customer not in instance"))
                continue
            if cid in seen:
                violations.append(
                    Violation("duplicate", route.vehicle_id, cid, f"already visited on route {seen[cid]}")
                )
            else:
                seen[cid] = route.vehicle_id

    for cid in by_id:
        if cid not in seen:
            violations.append(Violation("missing", None, cid, "customer not served"))

    specs = instance.vehicle_specs()
    used = sum(1 for r in plan.routes if r.customers)
    if used > len(specs):
        violations.append(
            Violation("fleet", None, None,
                      f"{used} routes used, only {len(specs)} vehicles available")
        )

    seen_vehicles: set[int] = set()
    for route in plan.routes:
        if not route.customers:
            continue
        spec = instance.vehicle_spec(route.vehicle_id)
        if spec is None:
            violations.append(
                Violation("fleet", route.vehicle_id, None,
                          f"vehicle {route.vehicle_id} is not in the fleet")
            )
            continue
        if route.vehicle_id in seen_vehicles:
            violations.append(
                Violation("fleet", route.vehicle_id, None,
                          f"vehicle {route.vehicle_id} is used by more than one route")
            )
        seen_vehicles.add(route.vehicle_id)
        prev = depot
        t = spec.shift_start
        load = 0
        for cid in route.customers:
            customer = by_id.get(cid)
            if customer is None:
                continue
            arrival = t + travel_time(prev, customer)
            start = max(arrival, customer.ready_time)
            if start > customer.due_time + 1e-9:
                violations.append(
                    Violation("time_window", route.vehicle_id, cid,
                              f"service starts {start:.1f}, due {customer.due_time:.1f}")
                )
            t = start + customer.service_time
            load += customer.demand
            prev = customer
        if load > spec.capacity:
            violations.append(
                Violation("capacity", route.vehicle_id, None,
                          f"load {load} > capacity {spec.capacity}")
            )
        back = t + travel_time(prev, depot)
        latest = spec.latest_return
        if back > latest + 1e-9:
            violations.append(
                Violation("shift_end", route.vehicle_id, None,
                          f"returns {back:.1f}, shift ends {spec.shift_end:.1f} "
                          f"(break {spec.break_minutes:.1f} min)")
            )

    return violations
