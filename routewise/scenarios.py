"""What-if runs: driver absent, demand +20 %, travel times -20 % / +20 %.

Each scenario is a modified copy of the instance, solved again and checked by the validator.

* driver_absent: benchmark — one vehicle fewer than the base plan used; depot layer — one van fewer
  than the depot's fleet (a 60-parcel van is dropped first, keeping a 100-parcel van if present).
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
    fleet = tuple(
        replace(v, shift_start=v.shift_start / factor, shift_end=v.shift_end / factor,
                break_minutes=v.break_minutes / factor)
        for v in instance.fleet
    )
    return replace(instance, depot=scaled(instance.depot),
                   customers=tuple(scaled(c) for c in instance.customers),
                   fleet=fleet)


def scale_demand(instance: Instance, percent: int) -> Instance:
    # integer ceiling, so 10 parcels + 20 % is exactly 12
    return replace(instance, customers=tuple(
        replace(c, demand=-(-c.demand * (100 + percent) // 100)) for c in instance.customers))


def run(instance: Instance, solve) -> list[dict]:
    """Solve the base case and every scenario with ``solve(instance) -> Plan``."""
    base = solve(instance)
    specs = instance.vehicle_specs()
    if isinstance(instance.fleet, tuple) and instance.fleet:
        # Depot layer: one driver does not come in. Drop a 60-parcel van (keep a 100-parcel van
        # if the depot has one), so the remaining fleet is a realistic mixed fleet.
        smallest = min(v.capacity for v in specs)
        drop = next(i for i, v in enumerate(specs) if v.capacity == smallest)
        fleet = tuple(v for i, v in enumerate(specs) if i != drop)
        absent = replace(instance, vehicle_count=len(fleet), fleet=fleet)
    else:
        # Homogeneous benchmark: one fewer than the vans the base plan actually used.
        target_fleet = max(1, min(len(specs), metrics.vehicles_used(base) - 1))
        absent = replace(instance, vehicle_count=target_fleet)
    cases = [
        ("base", instance, base),
        ("driver_absent", absent, None),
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
    parser.add_argument("--layer", choices=("benchmark", "depot"), default="benchmark",
                        help="benchmark instances, or the seeded depot scenario layer")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(config.DEPOT_SEEDS),
                        help="depot-layer seeds")
    args = parser.parse_args()
    if args.method == "S1":
        from .s1 import build_plan  # needs OR-Tools

        def solve(case):
            return build_plan(case, args.budget)
    else:
        solve = h1.build_plan

    wanted = {name.upper() for name in args.instances}
    suffix = "_depot" if args.layer == "depot" else ""
    out = config.ROOT / "reports" / f"scenarios_{args.method.lower()}{suffix}.csv"
    rows = []
    if args.layer == "benchmark":
        instances = [i for i in iter_instances(config.SOLOMON_DIR)
                     if not wanted or i.name in wanted]
    else:
        from .depot import make_depot_instance

        instances = []
        for base in iter_instances(config.SOLOMON_DIR):
            for seed in args.seeds:
                instance = make_depot_instance(base, seed)
                if instance is None:
                    continue
                if wanted and base.name not in wanted and instance.name not in wanted:
                    continue
                instances.append(instance)
    for instance in instances:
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
