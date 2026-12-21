"""Tests for the B1 baseline (today's practice rebuilt)."""

import unittest

from routewise.b1 import build_plan
from routewise.instances import Customer, Instance
from routewise.validator import validate


def make_instance():
    depot = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)
    customers = (
        Customer(1, 10.0, 0.0, 10, 0.0, 480.0, 5.0),
        Customer(2, 0.0, 10.0, 10, 0.0, 480.0, 5.0),
        Customer(3, -10.0, 0.0, 10, 0.0, 480.0, 5.0),
    )
    return Instance("toy", 2, 100, depot, customers)


class B1Tests(unittest.TestCase):
    def test_serves_every_customer_once(self):
        plan = build_plan(make_instance())
        served = [cid for route in plan.routes for cid in route.customers]
        self.assertEqual(sorted(served), [1, 2, 3])

    def test_deterministic(self):
        instance = make_instance()
        first = build_plan(instance)
        second = build_plan(instance)
        self.assertEqual(
            [route.customers for route in first.routes],
            [route.customers for route in second.routes],
        )

    def test_toy_plan_is_feasible(self):
        instance = make_instance()
        self.assertEqual(validate(instance, build_plan(instance)), [])

    def test_capacity_respected(self):
        instance = make_instance()
        by_id = instance.by_id()
        for route in build_plan(instance).routes:
            self.assertLessEqual(sum(by_id[cid].demand for cid in route.customers), instance.capacity)


if __name__ == "__main__":
    unittest.main()
