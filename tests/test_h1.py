"""Tests for H1 (savings + local search)."""

import unittest

from routewise.h1 import build_plan
from routewise.instances import Customer, Instance
from routewise.validator import validate

DEPOT = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)


def instance(customers, vehicles=2, capacity=100):
    return Instance("toy", vehicles, capacity, DEPOT, tuple(customers))


class H1Tests(unittest.TestCase):
    def test_feasible_and_complete(self):
        toy = instance([Customer(1, 10, 0, 10, 0, 480, 5), Customer(2, 0, 10, 10, 0, 480, 5),
                        Customer(3, -10, 0, 10, 0, 480, 5)])
        self.assertEqual(validate(toy, build_plan(toy)), [])

    def test_time_windows_set_the_order(self):
        toy = instance([Customer(1, 10, 0, 1, 100, 110, 0), Customer(2, 20, 0, 1, 0, 30, 0)],
                       vehicles=1)
        plan = build_plan(toy)
        self.assertEqual(plan.routes[0].customers, [2, 1])
        self.assertEqual(validate(toy, plan), [])

    def test_capacity_forces_two_routes(self):
        toy = instance([Customer(1, 10, 0, 60, 0, 480, 0), Customer(2, 11, 0, 60, 0, 480, 0)])
        plan = build_plan(toy)
        self.assertEqual(len(plan.routes), 2)
        self.assertEqual(validate(toy, plan), [])

    def test_deterministic(self):
        toy = instance([Customer(i, i % 5 * 7, i % 3 * 11, 10, 0, 480, 1) for i in range(1, 16)],
                       vehicles=3)
        self.assertEqual([r.customers for r in build_plan(toy).routes],
                         [r.customers for r in build_plan(toy).routes])

    def test_unreachable_customer_is_reported(self):
        toy = instance([Customer(1, 100, 0, 1, 0, 50, 0)])
        self.assertEqual([v.kind for v in validate(toy, build_plan(toy))], ["time_window"])


if __name__ == "__main__":
    unittest.main()
