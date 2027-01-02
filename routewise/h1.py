"""H1 — the team's own heuristic: Clarke–Wright savings + 2-opt / or-opt local search.

Written by the team so every step is explainable; it is also the transparent control that can be
debugged step by step.

1. Construction: one route per customer, then merge route ends in order of the distance saved,
   keeping only merges that respect capacity, time windows and the depot horizon.
2. Local search: 2-opt (reverse a segment of a route) and or-opt (move 1-3 consecutive customers
   within or between routes), taking improving moves until none is left.
3. Fleet repair: if there are more routes than vehicles, dissolve the smallest routes into the rest.
4. Sweep fallback: when savings + repair still needs more routes than the fleet, an angular
   sweep with best-position insertion is tried and the feasible routing with fewer routes is
   kept (important for the tight mixed-fleet depot days, where savings alone can over-split).
5. Mixed fleet: the search is run with the smallest and the largest capacity; routes are matched
   to vans largest-capacity-first and a plan is kept only if every route fits its assigned van.

Deterministic: the same instance gives the same plan (unless a time budget cuts the search short).
A plan that still breaks a rule is returned as it is and the validator reports it.

Run:  python -m routewise.h1
"""

from __future__ import annotations

import argparse
import math
import sqlite3
import time
from pathlib import Path

from . import config, metrics
from .instances import Instance, iter_instances, travel_time
from .plan import Plan, Route
from .store import save_result

EPS = 1e-9


class _Problem:
    """Node data and distances, indexed 0 (depot) .. n."""

    def __init__(self, instance: Instance, capacity: float | None = None):
        self.nodes = [instance.depot, *instance.customers]
        specs = instance.vehicle_specs()
        self.specs = specs
        # Mixed fleets are solved twice: once with the smallest capacity (every route fits
        # any van) and once with the largest capacity (routes are then matched to vehicles
        # largest-capacity-first and only kept if every route fits its assigned van).
        self.capacity = (capacity if capacity is not None
                         else min((v.capacity for v in specs), default=instance.capacity))
        self.caps = sorted((v.capacity for v in specs), reverse=True)
        self.mixed = len(set(self.caps)) > 1
        self.start_time = max((v.shift_start for v in specs), default=instance.depot.ready_time)
        self.horizon = min((v.latest_return for v in specs), default=instance.depot.due_time)
        self.fleet = len(specs)
        self.dist = [[travel_time(a, b) for b in self.nodes] for a in self.nodes]

    def length(self, route: list[int]) -> float:
        path = [0, *route, 0]
        return sum(self.dist[a][b] for a, b in zip(path, path[1:]))

    def feasible(self, route: list[int]) -> bool:
        """Capacity, time windows and return to the depot, checked stop by stop."""
        if sum(self.nodes[i].demand for i in route) > self.capacity:
            return False
        t, prev = self.start_time, 0
        for i in route:
            c = self.nodes[i]
            start = max(t + self.dist[prev][i], c.ready_time)
            if start > c.due_time + EPS:
                return False
            t, prev = start + c.service_time, i
        return t + self.dist[prev][0] <= self.horizon + EPS

    def packable(self, routes: list[list[int]]) -> bool:
        """Can these route loads be matched to the vehicle capacities, largest first?"""
        loads = sorted((sum(self.nodes[i].demand for i in route) for route in routes),
                       reverse=True)
        if not loads:
            return True
        if len(loads) > len(self.caps):
            return loads[0] <= self.caps[0] + EPS
        return all(load <= cap + EPS for load, cap in zip(loads, self.caps))


def _savings(p: _Problem) -> list[list[int]]:
    """Parallel Clarke–Wright: join the tail of one route to the head of another."""
    n = len(p.nodes) - 1
    d = p.dist
    routes = {i: [i] for i in range(1, n + 1)}
    owner = {i: i for i in range(1, n + 1)}
    pairs = sorted(
        ((d[i][0] + d[0][j] - d[i][j], i, j)
         for i in range(1, n + 1) for j in range(1, n + 1) if i != j),
        key=lambda s: (-s[0], s[1], s[2]),
    )
    for saving, i, j in pairs:
        if saving <= EPS:
            break
        a, b = owner[i], owner[j]
        if a == b or routes[a][-1] != i or routes[b][0] != j:
            continue
        merged = routes[a] + routes[b]
        if not p.feasible(merged):
            continue
        routes[a] = merged
        for k in routes.pop(b):
            owner[k] = a
    return [routes[k] for k in sorted(routes)]


def _two_opt(p: _Problem, routes: list[list[int]]) -> bool:
    """Apply the first improving, feasible segment reversal."""
    for r, route in enumerate(routes):
        base = p.length(route)
        for i in range(len(route) - 1):
            for j in range(i + 2, len(route) + 1):
                new = route[:i] + route[i:j][::-1] + route[j:]
                if (p.length(new) < base - EPS and p.feasible(new)
                        and p.packable(routes[:r] + [new] + routes[r + 1:])):
                    routes[r] = new
                    return True
    return False


def _or_opt(p: _Problem, routes: list[list[int]]) -> bool:
    """Apply the first improving, feasible move of 1-3 consecutive customers."""
    d = p.dist
    for a, source in enumerate(routes):
        for size in (1, 2, 3):
            for i in range(len(source) - size + 1):
                seg = source[i:i + size]
                rest = source[:i] + source[i + size:]
                prev = source[i - 1] if i else 0
                nxt = source[i + size] if i + size < len(source) else 0
                gain = d[prev][seg[0]] + d[seg[-1]][nxt] - d[prev][nxt]
                for b, other in enumerate(routes):
                    target = rest if a == b else other
                    for k in range(len(target) + 1):
                        left = target[k - 1] if k else 0
                        right = target[k] if k < len(target) else 0
                        cost = d[left][seg[0]] + d[seg[-1]][right] - d[left][right]
                        if cost >= gain - EPS:
                            continue
                        new = target[:k] + seg + target[k:]
                        if not p.feasible(new) or (a != b and not p.feasible(rest)):
                            continue
                        if a != b:
                            trial = [r for t, r in enumerate(routes) if t not in (a, b)]
                            trial += [rest, new]
                        else:
                            trial = [new if t == a else r for t, r in enumerate(routes)]
                        if not p.packable(trial):
                            continue
                        if a != b:
                            routes[b] = new
                            routes[a] = rest
                        else:
                            routes[b] = new
                        routes[:] = [r for r in routes if r]
                        return True
    return False


def _reduce_fleet(p: _Problem, routes: list[list[int]]) -> None:
    """While there are too many routes, move every customer of one route into the others."""
    while len(routes) > p.fleet:
        for victim in sorted(range(len(routes)), key=lambda r: len(routes[r])):
            trial = [list(r) for k, r in enumerate(routes) if k != victim]
            for c in routes[victim]:
                options = [
                    (p.length(r[:k] + [c] + r[k:]) - p.length(r), t, k)
                    for t, r in enumerate(trial) for k in range(len(r) + 1)
                    if p.feasible(r[:k] + [c] + r[k:])
                ]
                if not options:
                    break
                _, t, k = min(options)
                trial[t].insert(k, c)
            else:
                routes[:] = trial
                break
        else:
            return  # nothing can be dissolved; the validator reports "fleet"


def _sweep_once(p: _Problem, nodes: list[int], start: float,
                clockwise: bool) -> list[list[int]] | None:
    """Insert customers in angular order at their cheapest feasible position."""
    depot = p.nodes[0]
    order = sorted(
        nodes,
        key=lambda i: (((math.atan2(p.nodes[i].y - depot.y, p.nodes[i].x - depot.x) - start)
                        % (2 * math.pi)), i),
        reverse=clockwise,
    )
    routes: list[list[int]] = []
    for customer in order:
        best = None
        for a, route in enumerate(routes):
            old = p.length(route)
            for k in range(len(route) + 1):
                trial = route[:k] + [customer] + route[k:]
                if p.feasible(trial):
                    delta = p.length(trial) - old
                    if best is None or delta < best[0]:
                        best = (delta, a, k)
        if best is None:
            trial = routes + [[customer]]
            if not p.packable(trial):
                return None
            routes = trial
        else:
            trial_route = routes[best[1]][:best[2]] + [customer] + routes[best[1]][best[2]:]
            if not p.packable(routes[:best[1]] + [trial_route] + routes[best[1] + 1:]):
                return None
            routes[best[1]] = trial_route
    return routes


def _sweep(p: _Problem) -> list[list[int]]:
    """Try angular sweeps and keep the shortest routing with the fewest routes."""
    nodes = list(range(1, len(p.nodes)))
    if not nodes:
        return []
    depot = p.nodes[0]
    if len(nodes) <= 200:
        starts = sorted({round(math.atan2(p.nodes[i].y - depot.y, p.nodes[i].x - depot.x), 12)
                         for i in nodes})
    else:
        starts = [2 * math.pi * i / 36 for i in range(36)]
    best: list[list[int]] | None = None
    best_key = None
    for start in starts:
        for clockwise in (False, True):
            candidate = _sweep_once(p, nodes, start, clockwise)
            if candidate is None:
                continue
            key = (len(candidate), sum(p.length(r) for r in candidate))
            if best_key is None or key < best_key:
                best, best_key = candidate, key
            if len(best) <= p.fleet:
                return best
    return best or []


def _search(p: _Problem, time_left) -> list[list[int]]:
    """Savings + local search + fleet repair + sweep fallback for one capacity setting."""
    routes = _savings(p)
    while time_left() and (_two_opt(p, routes) or _or_opt(p, routes)):
        pass
    _reduce_fleet(p, routes)
    if len(routes) > p.fleet:
        swept = _sweep(p)
        if swept and len(swept) < len(routes):
            routes = swept
            _reduce_fleet(p, routes)
    while time_left() and (_two_opt(p, routes) or _or_opt(p, routes)):
        pass
    return routes


def _assign_vehicles(p: _Problem, routes: list[list[int]]) -> dict[int, int] | None:
    """Match routes to vehicles by load (largest route to largest van); None if impossible."""
    if len(routes) > len(p.specs):
        return None
    loads = [sum(p.nodes[i].demand for i in r) for r in routes]
    order = sorted(range(len(routes)), key=lambda i: (-loads[i], i))
    vehicles = sorted(p.specs, key=lambda v: (-v.capacity, v.vehicle_id))
    assignment: dict[int, int] = {}
    for i, vehicle in zip(order, vehicles):
        if loads[i] > vehicle.capacity + EPS:
            return None
        assignment[i] = vehicle.vehicle_id
    return assignment


def build_plan(instance: Instance, seed: int = 0, time_budget: float | None = None) -> Plan:
    """Run savings construction, then local search under time-window feasibility.

    ``seed`` is kept for a common method signature; H1 is deterministic and does not use it.
    For a mixed fleet the search is run with the smallest and the largest capacity; a plan is
    usable only when every route can be matched to a vehicle that is large enough.
    """
    started = time.perf_counter()
    p = _Problem(instance)

    def time_left() -> bool:
        return time_budget is None or time.perf_counter() - started < time_budget

    routes = _search(p, time_left)
    assignment = _assign_vehicles(p, routes)
    best = (routes, p, assignment) if assignment is not None else None
    capacities = {v.capacity for v in p.specs}
    if len(capacities) > 1 and time_left():
        big = _Problem(instance, capacity=max(capacities))
        big_routes = _search(big, time_left)
        big_assignment = _assign_vehicles(big, big_routes)
        if big_assignment is not None:
            big_cost = sum(big.length(r) for r in big_routes)
            if best is None or big_cost < sum(best[1].length(r) for r in best[0]) - EPS:
                best = (big_routes, big, big_assignment)
    if best is None:
        # Neither setting matched the capacities; try a sweep that keeps the load distribution
        # packable into the fleet.
        big = _Problem(instance, capacity=max(capacities))
        swept = _sweep(big)
        if swept:
            while time_left() and (_two_opt(big, swept) or _or_opt(big, swept)):
                pass
            assignment = _assign_vehicles(big, swept)
            if assignment is not None:
                best = (swept, big, assignment)
        if best is None:
            # Still impossible; return the small-van result and let the validator report it.
            best = (routes, p, None)
    routes, p, assignment = best

    plan = Plan(
        instance=instance.name,
        method="H1",
        routes=[
            Route(
                vehicle_id=(assignment[i] if assignment is not None
                            else p.specs[i].vehicle_id if i < len(p.specs)
                            else max((v.vehicle_id for v in p.specs), default=0)
                            + (i - len(p.specs) + 1)),
                customers=[p.nodes[i].customer_id for i in r],
            )
            for i, r in enumerate(routes)
        ],
        time_budget=time_budget,
    )
    plan.total_distance = metrics.total_distance(instance, plan)
    plan.runtime_s = time.perf_counter() - started
    return plan


def run_h1(db_path: str | Path | None = None, raw_dir: str | Path | None = None,
           time_budget: float | None = None, only: list[str] | None = None,
           verbose: bool = True) -> list[dict]:
    """Run H1 over the raw Solomon instances, validate and store the plans."""
    db_path = Path(db_path or config.DB_PATH)
    raw_dir = Path(raw_dir or config.DATA_RAW)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found - run `python -m routewise.etl` first")
    wanted = {name.upper() for name in only} if only else None
    conn = sqlite3.connect(db_path, timeout=60)
    rows = []
    for instance in iter_instances(raw_dir / "solomon"):
        if wanted and instance.name not in wanted:
            continue
        row = save_result(conn, instance, build_plan(instance, time_budget=time_budget))
        conn.commit()
        rows.append(row)
        if verbose:
            gap = row["gap_to_bks"]
            print(f"{row['instance']:8s} dist {row['distance']:9.2f}  vehicles {row['vehicles']:2d}  "
                  f"gap {gap * 100 if gap is not None else float('nan'):6.2f}%  "
                  f"violations {row['violations']}", flush=True)
    conn.close()
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run H1 on the Solomon instances.")
    parser.add_argument("instances", nargs="*", help="e.g. C101 R101; default: all")
    parser.add_argument("--budget", type=float, default=None,
                        help="optional local-search seconds per instance")
    args = parser.parse_args()
    run_h1(time_budget=args.budget, only=args.instances or None)
