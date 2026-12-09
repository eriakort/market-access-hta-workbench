"""Tests for E-value sensitivity calculations."""
import math

import pytest

from ma.rwe_sensitivity import calculate_e_value


def test_e_value_for_risk_ratio_above_one():
    result = calculate_e_value(30.0, 20.0)
    assert result.risk_ratio == pytest.approx(1.5)
    assert result.e_value == pytest.approx(2.3660254)
    assert result.direction == "higher risk with treatment"


def test_protective_risk_ratio_uses_reciprocal():
    result = calculate_e_value(10.0, 20.0)
    assert result.risk_ratio == pytest.approx(0.5)
    assert result.e_value == pytest.approx(3.41421356)
    assert result.direction == "lower risk with treatment"


def test_null_estimate_has_e_value_one():
    result = calculate_e_value(20.0, 20.0)
    assert result.e_value == 1.0
    assert result.direction == "null"


@pytest.mark.parametrize("treated, comparator", [(0, 20), (20, 0), (101, 20), (math.nan, 20)])
def test_invalid_risks_are_rejected(treated, comparator):
    with pytest.raises(ValueError):
        calculate_e_value(treated, comparator)
