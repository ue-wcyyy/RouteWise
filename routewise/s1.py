"""S1 — Google OR-Tools guided local search; CP-SAT on small instances.

Large instances run under a time budget (the solver returns its best plan at the deadline).
"""

from __future__ import annotations

from .instances import Instance
from .plan import Plan


def build_plan(instance: Instance, time_budget: float = 60.0, seed: int = 0) -> Plan:
    """Solve the CVRPTW with OR-Tools and return a Plan."""
    raise NotImplementedError("Week 2 task — see docs/planning/sprint_plan.md")
