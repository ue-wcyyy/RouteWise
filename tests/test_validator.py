"""Contract tests for the independent validator.

These tests describe what the validator must do; they are skipped until the validator is
implemented in week 1.
"""

import pytest

from routewise.instances import Customer, Instance
from routewise.plan import Plan, Route
from routewise.validator import validate


def make_instance() -> Instance:
    depot = Customer(0, 0.0, 0.0, 0, 0, 480, 0)
    c1 = Customer(1, 10.0, 0.0, 20, 0, 480, 5)
    c2 = Customer(2, 20.0, 0.0, 20, 0, 480, 5)
    return Instance("toy", 2, 40, depot, (c1, c2))


@pytest.mark.skip(reason="validator not implemented yet (week 1)")
def test_feasible_plan_has_no_violations():
    inst = make_instance()
    plan = Plan(instance="toy", method="B1", routes=[Route(1, [1, 2])])
    assert validate(inst, plan) == []


@pytest.mark.skip(reason="validator not implemented yet (week 1)")
def test_capacity_violation_detected():
    inst = make_instance()
    plan = Plan(instance="toy", method="B1", routes=[Route(1, [1, 2])])
    assert any(v.kind == "capacity" for v in validate(inst, plan))


@pytest.mark.skip(reason="validator not implemented yet (week 1)")
def test_duplicate_customer_detected():
    inst = make_instance()
    plan = Plan(instance="toy", method="B1", routes=[Route(1, [1, 1]), Route(2, [2])])
    assert any(v.kind == "duplicate" for v in validate(inst, plan))
