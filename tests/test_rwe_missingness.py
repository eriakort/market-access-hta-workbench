"""Tests for explicit missing-outcome sensitivity analysis."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_missingness import analyse_missing_outcomes


def test_missingness_analysis_retains_incomplete_followup_patients():
    result = analyse_missing_outcomes(make_cohort())
    assert result.n_treated == result.observed_treated + result.missing_treated
    assert result.n_comparator == result.observed_comparator + result.missing_comparator
    assert result.missing_treated > 0
    assert result.missing_comparator > 0


def test_default_assumption_reproduces_complete_case_risks_when_missing_rates_match():
    result = analyse_missing_outcomes(make_cohort())
    assert result.risk_treated == pytest.approx(result.complete_case_risk_treated)
    assert result.risk_comparator == pytest.approx(result.complete_case_risk_comparator)


def test_higher_treated_missing_event_risk_moves_risk_difference_up():
    baseline = analyse_missing_outcomes(make_cohort(), 0.0, 0.0)
    stress = analyse_missing_outcomes(make_cohort(), 0.5, 0.0)
    assert stress.risk_difference > baseline.risk_difference


def test_higher_comparator_missing_event_risk_moves_risk_difference_down():
    baseline = analyse_missing_outcomes(make_cohort(), 0.0, 0.0)
    stress = analyse_missing_outcomes(make_cohort(), 0.0, 0.5)
    assert stress.risk_difference < baseline.risk_difference


def test_worst_case_bounds_contain_assumption_based_estimate():
    result = analyse_missing_outcomes(make_cohort(), 0.2, 0.4)
    assert result.rd_lower_bound <= result.risk_difference <= result.rd_upper_bound


@pytest.mark.parametrize("treated, comparator", [(-0.1, 0.2), (0.2, 1.1)])
def test_missing_event_risks_must_be_probabilities(treated, comparator):
    with pytest.raises(ValueError, match="between 0 and 1"):
        analyse_missing_outcomes(make_cohort(), treated, comparator)


def test_small_cohort_fails_clearly():
    with pytest.raises(ValueError, match="five eligible"):
        analyse_missing_outcomes(make_cohort(10))
