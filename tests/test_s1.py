"""Tests for S1 (OR-Tools)."""

import unittest

try:
    from routewise.s1 import build_plan
except ImportError:  # OR-Tools not installed
    build_plan = None

from routewise.instances import Customer, Instance
from routewise.validator import validate

DEPOT = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)


def instance(customers, vehicles=2, capacity=100):
    return Instance("toy", vehicles, capacity, DEPOT, tuple(customers))


@unittest.skipIf(build_plan is None, "OR-Tools not installed")
class S1Tests(unittest.TestCase):
    def test_feasible_and_complete(self):
        toy = instance([Customer(1, 10, 0, 10, 0, 480, 5), Customer(2, 0, 10, 10, 0, 480, 5),
                        Customer(3, -10, 0, 10, 0, 480, 5)])
        self.assertEqual(validate(toy, build_plan(toy, 1)), [])

    def test_time_windows_set_the_order(self):
        toy = instance([Customer(1, 10, 0, 1, 100, 110, 0), Customer(2, 20, 0, 1, 0, 30, 0)],
                       vehicles=1)
        plan = build_plan(toy, 1)
        self.assertEqual(plan.routes[0].customers, [2, 1])
        self.assertEqual(validate(toy, plan), [])

    def test_exact_boundary_with_irrational_distance(self):
        toy = instance([Customer(1, 1, 1, 1, 0, 1.4143, 0)], vehicles=1)
        self.assertEqual(validate(toy, build_plan(toy, 1)), [])

    def test_capacity_forces_two_routes(self):
        toy = instance([Customer(1, 10, 0, 60, 0, 480, 0), Customer(2, 11, 0, 60, 0, 480, 0)])
        plan = build_plan(toy, 1)
        self.assertEqual(len(plan.routes), 2)
        self.assertEqual(validate(toy, plan), [])

    def test_unreachable_customer_is_reported_missing(self):
        toy = instance([Customer(1, 10, 0, 1, 0, 480, 0), Customer(2, 100, 0, 1, 0, 50, 0)])
        violations = validate(toy, build_plan(toy, 1))
        self.assertEqual([(v.kind, v.customer_id) for v in violations], [("missing", 2)])


if __name__ == "__main__":
    unittest.main()
