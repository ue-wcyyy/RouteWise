"""The Plan data model shared by B1, H1 and S1, plus a light result container."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Route:
    """One vehicle's day: the ordered customers it visits (depot excluded)."""

    vehicle_id: int
    customers: list[int] = field(default_factory=list)
    # optional schedule filled in by the method or by metrics:
    arrival: list[float] = field(default_factory=list)
    departure: list[float] = field(default_factory=list)
    load: float = 0.0


@dataclass
class Plan:
    """One day's assignment and sequence, produced by one method."""

    instance: str
    method: str                 # "B1" | "H1" | "S1"
    routes: list[Route] = field(default_factory=list)
    total_distance: float = 0.0
    seed: int | None = None
    time_budget: float | None = None
    runtime_s: float | None = None

    def served_customers(self) -> list[int]:
        return [c for r in self.routes for c in r.customers]
