"""Metrics computed from a Plan and an Instance (never from solver internals)."""

from __future__ import annotations

from .instances import Instance
from .plan import Plan


def total_distance(instance: Instance, plan: Plan) -> float:
    """Sum of route lengths including the return leg to the depot."""
    raise NotImplementedError


def vehicles_used(plan: Plan) -> int:
    """Number of routes with at least one customer."""
    return sum(1 for r in plan.routes if r.customers)


def on_time_pct(instance: Instance, plan: Plan) -> float:
    """Share of customers served inside their [ready_time, due_time] window."""
    raise NotImplementedError


def late_minutes(instance: Instance, plan: Plan) -> float:
    """Total lateness over all customers (0 for an on-time plan)."""
    raise NotImplementedError


def gap_to_best_known(distance: float, best_known: float) -> float:
    """Relative gap to a published best-known solution: (d - bks) / bks."""
    return (distance - best_known) / best_known
