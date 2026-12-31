"""Tests for the scenario transforms."""

import unittest

from routewise import h1, scenarios
from routewise.instances import Customer, Instance

DEPOT = Customer(0, 0.0, 0.0, 0, 0.0, 480.0, 0.0)
TOY = Instance("toy", 3, 100, DEPOT, (Customer(1, 10, 0, 10, 0, 100, 10),
                                      Customer(2, 0, 10, 15, 0, 100, 10)))


class ScenarioTests(unittest.TestCase):
    def test_demand_rounds_up_exactly(self):
        self.assertEqual([c.demand for c in scenarios.scale_demand(TOY, 20).customers], [12, 18])

    def test_slower_travel_shrinks_the_windows(self):
        self.assertAlmostEqual(scenarios.scale_travel(TOY, 1.25).customers[0].due_time, 80.0)

    def test_every_scenario_is_reported(self):
        rows = scenarios.run(TOY, h1.build_plan)
        self.assertEqual([r["scenario"] for r in rows], [
            "base", "driver_absent", "demand_up_20", "travel_minus_20", "travel_plus_20"])


if __name__ == "__main__":
    unittest.main()
