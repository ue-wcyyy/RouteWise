"""Depot operating scenario layer: generator, ETL registration and run linkage."""

import json
import math
import shutil
import sqlite3
import unittest
import uuid
from pathlib import Path

from routewise import config, h1, store
from routewise.depot import (BREAK_MINUTES, LATEST_RETURN, SHIFT_END,
                             make_depot_instance)
from routewise.etl import rebuild
from routewise.instances import Customer, Instance, parse_instance
from routewise.validator import validate

TMP = Path(__file__).resolve().parent / "_tmp"


def expected_capacities(n):
    size = max(3, min(6, math.ceil(n / 20)))
    return [60] * size if size <= 3 else [60] * (size - 1) + [100]


def base_instance(n=70):
    customers = []
    for i in range(1, n + 1):
        angle = 2 * math.pi * i / n
        radius = 8.0 + (i % 5) * 4.0
        customers.append(Customer(
            i, radius * math.cos(angle), radius * math.sin(angle),
            1 + (i % 4), 0.0, 1000.0, 2.0))
    return Instance("C101", 40, 50, Customer(0, 0.0, 0.0, 0, 0.0, 1000.0, 0.0),
                    tuple(customers))


def solomon_text(n):
    rows = ["VEHICLE", "NUMBER     CAPACITY", f"  {max(10, math.ceil(n / 3))}         50",
            "CUSTOMER", "CUST NO.  XCOORD  YCOORD  DEMAND  READY  DUE  SERVICE",
            " 0 0 0 0 0 480 0"]
    for i in range(1, n + 1):
        angle = 2 * math.pi * i / n
        radius = 8.0 + (i % 5) * 4.0
        rows.append(
            f" {i} {radius * math.cos(angle):.2f} {radius * math.sin(angle):.2f} "
            f"{1 + (i % 4)} 0 480 2")
    return "\n".join(rows) + "\n"


class DepotGeneratorTests(unittest.TestCase):
    def test_parameters_follow_the_proposal(self):
        base = base_instance()
        inst = make_depot_instance(base, 7)
        self.assertIsNotNone(inst)
        self.assertTrue(40 <= inst.n_customers <= 70)
        fleet = inst.vehicle_specs()
        self.assertTrue(3 <= len(fleet) <= 6)
        self.assertTrue(all(v.capacity in (60, 100) for v in fleet))
        self.assertTrue(all(v.shift_start == 0 and v.shift_end == SHIFT_END
                            and v.break_minutes == BREAK_MINUTES for v in fleet))
        self.assertEqual(inst.depot.due_time, SHIFT_END)
        for customer in inst.customers:
            self.assertAlmostEqual(customer.due_time - customer.ready_time,
                                   round(customer.due_time - customer.ready_time), places=6)
            self.assertIn(round(customer.due_time - customer.ready_time), (120, 180, 240))
            self.assertGreaterEqual(customer.ready_time, 0.0)
            self.assertLessEqual(customer.due_time, LATEST_RETURN)
        self.assertEqual(sum(c.demand for c in inst.customers),
                         round(0.6 * sum(v.capacity for v in fleet)))
        self.assertEqual([c.customer_id for c in inst.customers],
                         list(range(1, inst.n_customers + 1)))

    def test_generation_is_seeded_and_deterministic(self):
        base = base_instance()
        first = make_depot_instance(base, 7)
        second = make_depot_instance(base, 7)
        other = make_depot_instance(base, 8)
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertIsNone(make_depot_instance(base_instance(20), 7))

    def test_generated_day_is_solvable(self):
        inst = make_depot_instance(base_instance(), 7)
        plan = h1.build_plan(inst)
        self.assertEqual(validate(inst, plan), [])


class DepotEtlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TMP / uuid.uuid4().hex
        self.raw = self.tmp / "raw"
        (self.raw / "solomon").mkdir(parents=True)
        (self.raw / "solomon" / "c101.txt").write_text(solomon_text(70), encoding="utf-8")
        self.db = self.tmp / "test.db"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_etl_registers_depot_instance_and_scenario(self):
        counts = rebuild(self.raw, self.db, verbose=False)
        self.assertEqual(counts["depot_instances"], 1)
        self.assertEqual(counts["scenarios"], 1)
        conn = sqlite3.connect(self.db)
        sources = dict(conn.execute("SELECT source, COUNT(*) FROM depot GROUP BY source"))
        self.assertEqual(sources, {"benchmark": 1, "depot_scenario": 1})
        vehicles = conn.execute(
            "SELECT capacity, shift_start, shift_end, break_minutes FROM vehicles "
            "WHERE instance='C101_DEPOT_S7' ORDER BY capacity").fetchall()
        n = conn.execute("SELECT COUNT(*) FROM customers WHERE instance='C101_DEPOT_S7'"
                         ).fetchone()[0]
        self.assertEqual(sorted(v[0] for v in vehicles), sorted(expected_capacities(n)))
        self.assertTrue(all(v[1] == 0 and v[2] == 480 and v[3] == 30 for v in vehicles))
        params = conn.execute(
            "SELECT base_instance, params_json FROM scenarios "
            "WHERE scenario_id='C101_DEPOT_S7'").fetchone()
        self.assertEqual(params[0], "C101")
        self.assertEqual(json.loads(params[1])["seed"], 7)
        conn.close()

    def test_store_links_runs_to_scenario(self):
        rebuild(self.raw, self.db, verbose=False)
        inst = make_depot_instance(parse_instance(self.raw / "solomon" / "c101.txt"), 7)
        conn = sqlite3.connect(self.db)
        row = store.save_result(conn, inst, h1.build_plan(inst))
        conn.commit()
        stored = conn.execute(
            "SELECT scenario_id FROM runs WHERE instance=?", (inst.name,)).fetchone()[0]
        self.assertEqual(stored, inst.name)
        self.assertEqual(row["violations"], 0)
        conn.close()


if __name__ == "__main__":
    unittest.main()
