"""Validate a plan, measure it and save it to SQLite (shared by every method)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from . import metrics
from .instances import Instance
from .plan import Plan
from .validator import validate


def save_result(conn: sqlite3.Connection, instance: Instance, plan: Plan) -> dict:
    """Write ``plan`` to plans, plan_stops and runs; return the summary row."""
    violations = validate(instance, plan)
    result = metrics.evaluate(instance, plan)
    known = conn.execute("SELECT distance FROM best_known WHERE instance=?",
                         (instance.name,)).fetchone()
    gap = metrics.gap_to_best_known(result["distance"], known[0]) if known else None
    scenario = conn.execute("SELECT scenario_id FROM scenarios WHERE scenario_id=?",
                            (instance.name,)).fetchone()
    scenario_id = scenario[0] if scenario else None
    feasible = 0 if violations else 1
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    plan_id = f"{plan.method}-{instance.name}"

    conn.execute("DELETE FROM plan_stops WHERE plan_id=?", (plan_id,))
    conn.execute("DELETE FROM plans WHERE plan_id=?", (plan_id,))
    conn.execute(
        "INSERT INTO plans (plan_id, instance, method, seed, time_budget, feasible, "
        "total_distance, vehicles_used, late_minutes, on_time_pct, runtime_s, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (plan_id, instance.name, plan.method, plan.seed, plan.time_budget, feasible,
         result["distance"], result["vehicles_used"], result["late_minutes"],
         result["on_time_pct"], plan.runtime_s, now),
    )
    for route in plan.routes:
        arrivals, departures, loads, _ = metrics.route_schedule(instance, route)
        conn.executemany(
            "INSERT INTO plan_stops (plan_id, route_id, seq, customer_id, arrival, departure, "
            "load_after) VALUES (?,?,?,?,?,?,?)",
            [(plan_id, route.vehicle_id, seq, cid, arr, dep, load)
             for seq, (cid, arr, dep, load) in enumerate(
                 zip(route.customers, arrivals, departures, loads), start=1)],
        )
    conn.execute(
        "INSERT INTO runs (instance, method, seed, time_budget, runtime_s, distance, vehicles, "
        "gap_to_bks, validator_ok, scenario_id, executed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (instance.name, plan.method, plan.seed, plan.time_budget, plan.runtime_s,
         result["distance"], result["vehicles_used"], gap, feasible, scenario_id, now),
    )
    return {
        "instance": instance.name,
        "distance": result["distance"],
        "vehicles": result["vehicles_used"],
        "on_time_pct": result["on_time_pct"],
        "late_minutes": result["late_minutes"],
        "gap_to_bks": gap,
        "violations": len(violations),
    }
