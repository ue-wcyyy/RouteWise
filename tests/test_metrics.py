"""Metric tests."""

import unittest

from routewise import metrics
from routewise.instances import Customer, Instance
from routewise.plan import Plan, Route


def make_instance():
    depot = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)
    c1 = Customer(1, 10.0, 0.0, 20, 0.0, 480.0, 5.0)
    c2 = Customer(2, 20.0, 0.0, 20, 0.0, 480.0, 5.0)
    return Instance("toy", 2, 40, depot, (c1, c2))


class MetricsTests(unittest.TestCase):
    def test_total_distance(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        self.assertAlmostEqual(metrics.total_distance(make_instance(), plan), 40.0)

    def test_evaluate(self):
        plan = Plan("toy", "B1", routes=[Route(1, [1, 2])])
        result = metrics.evaluate(make_instance(), plan)
        self.assertEqual(result["on_time_count"], 2)
        self.assertAlmostEqual(result["late_minutes"], 0.0)
        self.assertEqual(result["vehicles_used"], 1)

    def test_gap_to_best_known(self):
        self.assertAlmostEqual(metrics.gap_to_best_known(110.0, 100.0), 0.1)


if __name__ == "__main__":
    unittest.main()
