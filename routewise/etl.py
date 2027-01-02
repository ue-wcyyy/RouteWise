"""Raw benchmark files -> SQLite. One idempotent command:

    python -m routewise.etl

Reads only from ``data/raw``; writes ``data/routewise.db`` (schema from ``sql/schema.sql``).
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

from . import config
from .depot import depot_params, make_depot_instance
from .instances import iter_instances, travel_time


def _read_best_known(raw_dir: Path) -> dict[str, tuple[int, float]]:
    """Read every ``bks_*.csv`` file (data/bks and data/raw): instance, vehicles, distance."""
    out: dict[str, tuple[int, float]] = {}
    paths = sorted(raw_dir.glob("bks_*.csv")) + sorted((raw_dir.parent / "bks").glob("bks_*.csv"))
    for path in paths:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                name = (row.get("instance") or "").strip().upper()
                if not name:
                    continue
                out[name] = (int(row["vehicles"]), float(row["distance"]))
    return out


def _write_instance(conn: sqlite3.Connection, instance, source: str, day: str) -> int:
    """Insert one instance and its rows; return the number of distance-matrix rows."""
    depot = instance.depot
    conn.execute(
        "INSERT INTO depot (depot_id, instance, x, y, time_horizon, capacity, vehicle_count, "
        "source) VALUES (?,?,?,?,?,?,?,?)",
        (depot.customer_id, instance.name, depot.x, depot.y, depot.due_time,
         instance.capacity, instance.vehicle_count, source),
    )
    conn.executemany(
        "INSERT INTO customers (instance, customer_id, x, y, demand, ready_time, due_time, "
        "service_time) VALUES (?,?,?,?,?,?,?,?)",
        [(instance.name, c.customer_id, c.x, c.y, c.demand, c.ready_time, c.due_time,
          c.service_time) for c in instance.customers],
    )
    conn.executemany(
        "INSERT INTO orders (instance, order_id, customer_id, day) VALUES (?,?,?,?)",
        [(instance.name, c.customer_id, c.customer_id, day) for c in instance.customers],
    )
    conn.executemany(
        "INSERT INTO vehicles (instance, vehicle_id, capacity, shift_start, shift_end, "
        "break_minutes) VALUES (?,?,?,?,?,?)",
        [(instance.name, v.vehicle_id, v.capacity, v.shift_start, v.shift_end,
          v.break_minutes) for v in instance.vehicle_specs()],
    )
    nodes = [depot, *instance.customers]
    matrix = [
        (instance.name, a.customer_id, b.customer_id, travel_time(a, b), travel_time(a, b))
        for a in nodes for b in nodes
    ]
    conn.executemany(
        "INSERT INTO distance_matrix (instance, from_id, to_id, distance, travel_time) "
        "VALUES (?,?,?,?,?)",
        matrix,
    )
    return len(matrix)


def rebuild(raw_dir: str | Path | None = None, db_path: str | Path | None = None,
            verbose: bool = True) -> dict:
    """Create/refresh the database from data/raw (idempotent: deletes and rebuilds the file)."""
    raw_dir = Path(raw_dir or config.DATA_RAW)
    db_path = Path(db_path or config.DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    conn.executescript(config.SCHEMA_SQL.read_text(encoding="utf-8"))
    counts = {"instances": 0, "customers": 0, "vehicles": 0, "distance_rows": 0,
              "depot_instances": 0, "scenarios": 0, "best_known": 0}
    bases: list = []

    for folder in (raw_dir / "solomon", raw_dir / "solomon25", raw_dir / "solomon50",
                   raw_dir / "homberger"):
        if not folder.exists():
            continue
        for instance in iter_instances(folder):
            counts["instances"] += 1
            rows = _write_instance(conn, instance, "benchmark", "benchmark")
            counts["customers"] += instance.n_customers
            counts["vehicles"] += instance.vehicle_count
            counts["distance_rows"] += rows
            if folder == raw_dir / "solomon":
                bases.append(instance)
            if verbose:
                print(f"  loaded {instance.name:8s} {instance.n_customers:4d} customers, "
                      f"{instance.vehicle_count:3d} vehicles")

    # Depot operating scenario layer: one seeded day per Solomon100 base (proposal §5).
    for base in bases:
        for seed in config.DEPOT_SEEDS:
            instance = make_depot_instance(base, seed)
            if instance is None:
                continue
            rows = _write_instance(conn, instance, "depot_scenario", "depot")
            conn.execute(
                "INSERT INTO scenarios (scenario_id, name, base_instance, params_json, "
                "description) VALUES (?,?,?,?,?)",
                (instance.name, "depot", base.name,
                 json.dumps(depot_params(instance, seed), sort_keys=True),
                 "Depot operating scenario layer: seeded sample of orders, mixed fleet, "
                 "8-hour shift with a reserved 30-minute break, 2-4 hour customer windows."),
            )
            counts["instances"] += 1
            counts["depot_instances"] += 1
            counts["scenarios"] += 1
            counts["customers"] += instance.n_customers
            counts["vehicles"] += instance.vehicle_count
            counts["distance_rows"] += rows
            if verbose:
                print(f"  depot   {instance.name:20s} {instance.n_customers:4d} customers, "
                      f"{instance.vehicle_count} vehicles")

    for name, (vehicles, distance) in _read_best_known(raw_dir).items():
        conn.execute(
            "INSERT OR REPLACE INTO best_known (instance, vehicles, distance, reference) "
            "VALUES (?,?,?,?)",
            (name, vehicles, distance, "SINTEF TOP VRPTW library"),
        )
        counts["best_known"] += 1

    conn.commit()
    conn.close()
    return counts


if __name__ == "__main__":
    summary = rebuild()
    print("database rebuilt:", summary)
