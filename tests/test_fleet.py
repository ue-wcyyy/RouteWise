"""Heterogeneous fleet, shift start and reserved break."""

import unittest

from routewise import b1, h1, metrics, scenarios
from routewise.instances import Customer, Instance, Vehicle
from routewise.plan import Plan, Route
from routewise.validator import validate

try:
    from routewise.s1 import build_plan as build_s1
except Exception:  # OR-Tools is optional for the test suite
    build_s1 = None


def customer(cid, x=10.0, demand=1, ready=0.0, due=480.0, service=0.0):
    return Customer(cid, x, 0.0, demand, ready, due, service)


def make(fleet, customers, name="TOY"):
    depot = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)
    return Instance(name, len(fleet), max(v.capacity for v in fleet), depot,
                    tuple(customers), tuple(fleet))


class FleetTests(unittest.TestCase):
    def test_vehicle_specs_use_fleet_when_present(self):
        fleet = (Vehicle(1, 60, 0, 480, 30), Vehicle(2, 100, 0, 480, 30))
        inst = make(fleet, [customer(1)])
        self.assertEqual(inst.vehicle_specs(), fleet)
        self.assertEqual(inst.vehicle_spec(2).capacity, 100)
        self.assertEqual(inst.vehicle_spec(1).latest_return, 450)

    def test_benchmark_instance_synthesises_homogeneous_fleet(self):
        inst = Instance("C101", 3, 200,
                        Customer(0, 0, 0, 0, 0, 480, 0), (customer(1),))
        specs = inst.vehicle_specs()
        self.assertEqual([v.vehicle_id for v in specs], [1, 2, 3])
        self.assertTrue(all(v.capacity == 200 and v.break_minutes == 0 for v in specs))

    def test_validator_uses_vehicle_capacity(self):
        fleet = (Vehicle(1, 10, 0, 480, 0), Vehicle(2, 100, 0, 480, 0))
        inst = make(fleet, [customer(1, demand=20)])
        self.assertIn("capacity", [v.kind for v in validate(
            inst, Plan(inst.name, "B1", [Route(1, [1])]))])
        self.assertEqual(validate(inst, Plan(inst.name, "B1", [Route(2, [1])])), [])

    def test_validator_checks_unknown_and_duplicate_vehicle(self):
        fleet = (Vehicle(1, 100, 0, 480, 0),)
        inst = make(fleet, [customer(1), customer(2)])
        unknown = validate(inst, Plan(inst.name, "B1", [Route(9, [1])]))
        self.assertEqual(sorted(v.kind for v in unknown), ["fleet", "missing"])
        duplicate = validate(inst, Plan(inst.name, "B1",
                                        [Route(1, [1]), Route(1, [2])]))
        self.assertIn("fleet", [v.kind for v in duplicate])

    def test_shift_start_moves_departure(self):
        fleet = (Vehicle(1, 50, 60, 480, 0),)
        inst = make(fleet, [customer(1, x=10, due=100)])
        plan = Plan(inst.name, "H1", [Route(1, [1])])
        arrivals, _, _, back = metrics.route_schedule(inst, plan.routes[0])
        self.assertAlmostEqual(arrivals[0], 70.0)
        self.assertAlmostEqual(back, 80.0)
        self.assertEqual(validate(inst, plan), [])

    def test_reserved_break_shortens_the_day(self):
        fleet = (Vehicle(1, 50, 0, 480, 30),)
        inst = make(fleet, [customer(1, x=10, service=440)])
        plan = Plan(inst.name, "B1", [Route(1, [1])])
        kinds = [v.kind for v in validate(inst, plan)]
        self.assertIn("shift_end", kinds)
        self.assertTrue(any("break 30.0" in v.detail for v in validate(inst, plan)))

    def test_b1_and_h1_respect_mixed_fleet(self):
        fleet = (Vehicle(1, 30, 0, 480, 0), Vehicle(2, 100, 0, 480, 0))
        inst = make(fleet, [customer(i, x=5.0 * i, demand=10) for i in range(1, 5)])
        for build in (b1.build_plan, h1.build_plan):
            plan = build(inst)
            self.assertEqual(validate(inst, plan), [], build.__module__)
            self.assertTrue({r.vehicle_id for r in plan.routes} <= {1, 2})

    def test_depot_driver_absent_keeps_the_large_van(self):
        fleet = (Vehicle(1, 60, 0, 480, 30), Vehicle(2, 100, 0, 480, 30))
        inst = make(fleet, [customer(i, x=5.0 * i, demand=10) for i in range(1, 5)])
        rows = {row["scenario"]: row for row in scenarios.run(inst, h1.build_plan)}
        self.assertEqual(rows["driver_absent"]["fleet"], 1)
        self.assertLessEqual(rows["driver_absent"]["vehicles"], 1)

    @unittest.skipIf(build_s1 is None, "OR-Tools not installed")
    def test_s1_uses_each_vehicle_capacity(self):
        fleet = (Vehicle(1, 60, 0, 480, 0), Vehicle(2, 100, 0, 480, 0))
        inst = make(fleet, [customer(i, x=2.0 * i, demand=40) for i in range(1, 4)])
        plan = build_s1(inst, 2)
        self.assertEqual(validate(inst, plan), [])
        self.assertEqual(len(plan.routes), 2)
        for route in plan.routes:
            load = sum(inst.by_id()[cid].demand for cid in route.customers)
            self.assertLessEqual(load, inst.vehicle_spec(route.vehicle_id).capacity)


if __name__ == "__main__":
    unittest.main()
