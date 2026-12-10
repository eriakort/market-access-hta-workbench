"""Tests for covariate-adjusted Cox modelling."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_cox import analyse_cox


def test_cox_model_is_reproducible_and_returns_adjusted_hazard_ratios():
    first = analyse_cox(make_cohort())
    second = analyse_cox(make_cohort())
    assert first == second
    assert first.converged
    assert first.n >= 40
    assert first.events >= 20
    assert len(first.coefficients) == 6
    treatment = first.coefficients[0]
    assert treatment.covariate == "Treatment"
    assert treatment.hazard_ratio > 0
    assert 0 < treatment.ci_lower <= treatment.ci_upper
    assert 0 <= treatment.p_value <= 1


def test_cox_model_reports_proportional_hazards_screen_and_limitations():
    result = analyse_cox(make_cohort())
    assert len(result.diagnostics) == 6
    assert all(0 <= item.p_value <= 1 for item in result.diagnostics)
    assert any("Schoenfeld" in warning for warning in result.warnings)
    assert any("unmeasured confounding" in warning for warning in result.warnings)


def test_cox_model_rejects_small_cohort():
    with pytest.raises(ValueError, match="40 eligible"):
        analyse_cox(make_cohort(10))


def test_cox_model_rejects_too_few_events():
    with pytest.raises(ValueError, match="20 observed events"):
        analyse_cox(make_cohort(120, seed=3))


def test_cox_model_rejects_nonconvergence():
    with pytest.raises(ValueError, match="did not converge"):
        analyse_cox(make_cohort(), max_iterations=0)
