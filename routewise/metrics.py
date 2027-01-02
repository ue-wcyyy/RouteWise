"""Metrics computed from a Plan and an Instance (never from solver internals)."""

from __future__ import annotations

from .instances import Instance, travel_time
from .plan import Plan


def route_schedule(instance: Instance, route) -> tuple[list[float], list[float], list[float], float]:
    """Arrival, departure times and cumulative load per stop, plus the return time."""
    by_id = instance.by_id()
    depot = instance.depot
    spec = instance.vehicle_spec(route.vehicle_id)
    t = spec.shift_start if spec is not None else depot.ready_time
    prev = depot
    arrivals: list[float] = []
    departures: list[float] = []
    loads: list[float] = []
    load = 0.0
    for cid in route.customers:
        customer = by_id[cid]
        arrival = t + travel_time(prev, customer)
        start = max(arrival, customer.ready_time)
        arrivals.append(arrival)
        departures.append(start + customer.service_time)
        load += customer.demand
        loads.append(load)
        t = start + customer.service_time
        prev = customer
    back = t + travel_time(prev, depot)
    return arrivals, departures, loads, back


def total_distance(instance: Instance, plan: Plan) -> float:
    """Sum of route lengths including the return leg to the depot."""
    by_id = instance.by_id()
    depot = instance.depot
    total = 0.0
    for route in plan.routes:
        prev = depot
        for cid in route.customers:
            customer = by_id[cid]
            total += travel_time(prev, customer)
            prev = customer
        total += travel_time(prev, depot)
    return total


def vehicles_used(plan: Plan) -> int:
    """Number of routes with at least one customer."""
    return sum(1 for r in plan.routes if r.customers)


def on_time_pct(instance: Instance, plan: Plan) -> float:
    """Share of customers served inside their [ready_time, due_time] window."""
    return 100.0 * evaluate(instance, plan)["on_time_count"] / instance.n_customers


def late_minutes(instance: Instance, plan: Plan) -> float:
    """Total lateness over all customers (0 for an on-time plan)."""
    return evaluate(instance, plan)["late_minutes"]


def evaluate(instance: Instance, plan: Plan) -> dict:
    """Metrics derived from the plan only (no solver internals)."""
    by_id = instance.by_id()
    depot = instance.depot
    on_time = 0
    late = 0.0
    served = 0
    for route in plan.routes:
        spec = instance.vehicle_spec(route.vehicle_id)
        t = spec.shift_start if spec is not None else depot.ready_time
        prev = depot
        for cid in route.customers:
            customer = by_id.get(cid)
            if customer is None:
                continue
            served += 1
            arrival = t + travel_time(prev, customer)
            start = max(arrival, customer.ready_time)
            if start <= customer.due_time + 1e-9:
                on_time += 1
            else:
                late += start - customer.due_time
            t = start + customer.service_time
            prev = customer
    return {
        "distance": total_distance(instance, plan),
        "vehicles_used": vehicles_used(plan),
        "served": served,
        "customers": instance.n_customers,
        "on_time_count": on_time,
        "on_time_pct": 100.0 * on_time / instance.n_customers if instance.n_customers else 0.0,
        "late_minutes": late,
    }


def gap_to_best_known(distance: float, best_known: float) -> float:
    """Relative gap to a published best-known solution: (d - bks) / bks."""
    return (distance - best_known) / best_known
