"""Independent feasibility checker.

This module must never import a solver. It re-derives feasibility from the instance data and a
plan: one visit per customer, vehicle capacity, customer time windows, shift length and return to
the depot. The result is a list of violations — an empty list means the plan is feasible.
"""

from __future__ import annotations

from dataclasses import dataclass

from .instances import Instance
from .plan import Plan


@dataclass(frozen=True)
class Violation:
    """One reason a plan is not feasible."""

    kind: str          # capacity | time_window | shift_end | duplicate | missing | unknown
    route_id: int | None
    customer_id: int | None
    detail: str


def validate(instance: Instance, plan: Plan) -> list[Violation]:
    """Return all violations found in ``plan``; empty list = feasible."""
    raise NotImplementedError("Week 1 task — validator contract in tests/test_validator.py")
