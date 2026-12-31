"""What-if runs: driver absent, demand +20 %, travel times -20 % / +20 %.

Each scenario is a modified copy of the instance, solved again and checked by the validator.

* driver_absent: one vehicle fewer than the base plan of the same method used.
* demand_up_20: every parcel demand x 1.2 (rounded up).
* travel x f: time windows, service times and horizon divided by f, which is equivalent to
  multiplying every travel time by f. Distances are unchanged.

Run:  python -m routewise.scenarios C101 R101 RC101 --method S1 --budget 30
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import replace

from . import config, h1, metrics
from .instances import Instance, iter_instances
from .validator import validate


def scale_travel(instance: Instance, factor: float) -> Instance:
    def scaled(c):
        return replace(c, ready_time=c.ready_time / factor, due_time=c.due_time / factor,
                       service_time=c.service_time / factor)
    return replace(instance, depot=scaled(instance.depot),
                   customers=tuple(scaled(c) for c in instance.customers))


def scale_demand(instance: Instance, percent: int) -> Instance:
    # integer ceiling, so 10 parcels + 20 % is exactly 12
    return replace(instance, customers=tuple(
        replace(c, demand=-(-c.demand * (100 + percent) // 100)) for c in instance.customers))


def run(instance: Instance, solve) -> list[dict]:
    """Solve the base case and every scenario with ``solve(instance) -> Plan``."""
    base = solve(instance)
    cases = [
        ("base", instance, base),
        ("driver_absent",
         replace(instance, vehicle_count=max(1, metrics.vehicles_used(base) - 1)), None),
        ("demand_up_20", scale_demand(instance, 20), None),
        ("travel_minus_20", scale_travel(instance, 0.8), None),
        ("travel_plus_20", scale_travel(instance, 1.2), None),
    ]
    rows = []
    for name, case, plan in cases:
        plan = plan or solve(case)
        violations = validate(case, plan)
        result = metrics.evaluate(case, plan)
        rows.append({
            "instance": instance.name,
            "method": plan.method,
            "scenario": name,
            "fleet": case.vehicle_count,
            "vehicles": result["vehicles_used"],
            "distance": round(result["distance"], 2),
            "unserved": sum(v.kind == "missing" for v in violations),
            "on_time_pct": round(result["on_time_pct"], 1),
            "violations": len(violations),
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Scenario and sensitivity runs.")
    parser.add_argument("instances", nargs="*", help="e.g. C101 R101; default: all")
    parser.add_argument("--method", choices=("H1", "S1"), default="S1")
    parser.add_argument("--budget", type=float, default=30.0, help="seconds per solve (S1)")
    args = parser.parse_args()
    if args.method == "S1":
        from .s1 import build_plan  # needs OR-Tools

        def solve(case):
            return build_plan(case, args.budget)
    else:
        solve = h1.build_plan

    wanted = {name.upper() for name in args.instances}
    out = config.ROOT / "reports" / f"scenarios_{args.method.lower()}.csv"
    rows = []
    for instance in iter_instances(config.SOLOMON_DIR):
        if wanted and instance.name not in wanted:
            continue
        for row in run(instance, solve):
            rows.append(row)
            print(row, flush=True)
    if not rows:
        raise SystemExit(f"no instances found in {config.SOLOMON_DIR}")
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("written:", out)


if __name__ == "__main__":
    main()
