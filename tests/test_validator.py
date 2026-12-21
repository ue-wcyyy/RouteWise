"""Contract tests for the independent validator."""

import unittest

from routewise.instances import Customer, Instance
from routewise.plan import Plan, Route
from routewise.validator import validate


def make_instance(capacity=40, vehicle_count=2, depot_due=480.0, c1_due=480.0, c2_due=480.0):
    depot = Customer(0, 0.0, 0.0, 0, 0.0, depot_due, 0.0)
    c1 = Customer(1, 10.0, 0.0, 20, 0.0, c1_due, 5.0)
    c2 = Customer(2, 20.0, 0.0, 20, 0.0, c2_due, 5.0)
    return Instance("toy", vehicle_count, capacity, depot, (c1, c2))


def kinds(violations):
    return {v.kind for v in violations}


class ValidatorTests(unittest.TestCase):
    def test_feasible_plan_has_no_violations(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        self.assertEqual(validate(make_instance(), plan), [])

    def test_capacity_violation_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        self.assertIn("capacity", kinds(validate(make_instance(capacity=30), plan)))

    def test_duplicate_customer_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 1]), Route(2, [2])])
        self.assertIn("duplicate", kinds(validate(make_instance(), plan)))

    def test_missing_customer_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1])])
        self.assertIn("missing", kinds(validate(make_instance(), plan)))

    def test_time_window_violation_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        self.assertIn("time_window", kinds(validate(make_instance(c1_due=5.0), plan)))

    def test_shift_end_violation_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        self.assertIn("shift_end", kinds(validate(make_instance(depot_due=15.0), plan)))

    def test_unknown_customer_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2, 99])])
        self.assertIn("unknown", kinds(validate(make_instance(), plan)))

    def test_fleet_size_violation_detected(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1]), Route(2, [2])])
        self.assertIn("fleet", kinds(validate(make_instance(vehicle_count=1), plan)))


if __name__ == "__main__":
    unittest.main()
