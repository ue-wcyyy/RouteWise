"""B1 — today's practice rebuilt: zone-first assignment + nearest-neighbour sequencing.

This is the yardstick for every gain. It must be deterministic: the same instance always produces
the same plan, with no randomness.
"""

from __future__ import annotations

from .instances import Instance
from .plan import Plan


def build_plan(instance: Instance) -> Plan:
    """Reproduce current practice: assign by postcode zone, sequence by nearest neighbour."""
    raise NotImplementedError("Week 1 task — see docs/planning/sprint_plan.md")
