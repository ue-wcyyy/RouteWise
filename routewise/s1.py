"""S1 — Google OR-Tools routing with guided local search (CVRPTW).

Time windows, capacity, fleet size and the depot horizon are hard constraints, so lateness is
zero in any complete plan and the objective is total distance. If not every customer can be
served, the plan leaves some out and the validator reports them as ``missing``.

Run:  python -m routewise.s1 --budget 30
"""

from __future__ import annotations

import argparse
import math
import sqlite3
import time
from pathlib import Path

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from . import config, metrics
from .instances import Instance, iter_instances, travel_time
from .plan import Plan, Route
from .store import save_result

# OR-Tools works in integers. Travel times are rounded UP so a plan the solver accepts
# is never late when the validator re-checks it with exact distances.
SCALE = 10_000
# Cost of leaving one customer out: far above any detour, so it happens only when unavoidable.
DROP_PENALTY = 10**10


def build_plan(instance: Instance, time_budget: float = 60.0, seed: int = 0) -> Plan:
    """Solve the CVRPTW with OR-Tools and return a Plan.

    ``seed`` is kept for a common method signature; this search does not use it.
    """
    started = time.perf_counter()
    nodes = [instance.depot, *instance.customers]
    specs = instance.vehicle_specs()
    num_vehicles = len(specs)
    manager = pywrapcp.RoutingIndexManager(len(nodes), num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    dist = [[round(travel_time(a, b) * SCALE) for b in nodes] for a in nodes]
    times = [[math.ceil((a.service_time + travel_time(a, b)) * SCALE - 1e-6) for b in nodes]
             for a in nodes]
    cost = routing.RegisterTransitCallback(
        lambda i, j: dist[manager.IndexToNode(i)][manager.IndexToNode(j)])
    duration = routing.RegisterTransitCallback(
        lambda i, j: times[manager.IndexToNode(i)][manager.IndexToNode(j)])
    demand = routing.RegisterUnaryTransitCallback(
        lambda i: nodes[manager.IndexToNode(i)].demand)
    routing.SetArcCostEvaluatorOfAllVehicles(cost)
    routing.AddDimensionWithVehicleCapacity(
        demand, 0, [spec.capacity for spec in specs], True, "load")

    min_start = math.ceil(min(spec.shift_start for spec in specs) * SCALE)
    horizon = math.floor(max(spec.latest_return for spec in specs) * SCALE + 1e-6)
    routing.AddDimension(duration, horizon, horizon, False, "time")
    clock = routing.GetDimensionOrDie("time")
    for vehicle, spec in enumerate(specs):
        start = math.ceil(spec.shift_start * SCALE)
        end = math.floor(spec.latest_return * SCALE + 1e-6)
        clock.CumulVar(routing.Start(vehicle)).SetRange(start, start)
        clock.CumulVar(routing.End(vehicle)).SetRange(start, end)

    for node, customer in enumerate(nodes[1:], start=1):
        index = manager.NodeToIndex(node)
        routing.AddDisjunction([index], DROP_PENALTY)
        ready = math.ceil(customer.ready_time * SCALE)
        due = math.floor(customer.due_time * SCALE + 1e-6)
        if max(ready, min_start) <= due:
            clock.CumulVar(index).SetRange(max(ready, min_start), due)
        else:
            routing.ActiveVar(index).SetValue(0)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(max(1, int(time_budget * 1000)))

    solution = routing.SolveWithParameters(params)
    routes: list[Route] = []
    if solution is not None:
        for vehicle, spec in enumerate(specs):
            index = solution.Value(routing.NextVar(routing.Start(vehicle)))
            stops = []
            while not routing.IsEnd(index):
                stops.append(nodes[manager.IndexToNode(index)].customer_id)
                index = solution.Value(routing.NextVar(index))
            if stops:
                routes.append(Route(vehicle_id=spec.vehicle_id, customers=stops))

    plan = Plan(instance=instance.name, method="S1", routes=routes,
                time_budget=time_budget)
    plan.total_distance = metrics.total_distance(instance, plan)
    plan.runtime_s = time.perf_counter() - started
    return plan


def run_s1(db_path: str | Path | None = None, raw_dir: str | Path | None = None,
           time_budget: float = config.TIME_BUDGET_SMALL, only: list[str] | None = None,
           verbose: bool = True) -> list[dict]:
    """Run S1 over the raw Solomon instances, validate and store the plans."""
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
        row = save_result(conn, instance, build_plan(instance, time_budget))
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
    parser = argparse.ArgumentParser(description="Run S1 (OR-Tools) on the Solomon instances.")
    parser.add_argument("instances", nargs="*", help="e.g. C101 R101; default: all")
    parser.add_argument("--budget", type=float, default=config.TIME_BUDGET_SMALL,
                        help="seconds per instance")
    args = parser.parse_args()
    run_s1(time_budget=args.budget, only=args.instances or None)
