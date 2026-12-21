"""H1 — the team's own heuristic: Clarke–Wright savings + 2-opt / or-opt local search.

Written by the team so every step is explainable; it is also the transparent control that can be
debugged step by step.
"""

from __future__ import annotations

from .instances import Instance
from .plan import Plan


def build_plan(instance: Instance, seed: int = 0, time_budget: float | None = None) -> Plan:
    """Run savings construction, then local search under time-window feasibility."""
    raise NotImplementedError("Week 2 task — see docs/planning/sprint_plan.md")
