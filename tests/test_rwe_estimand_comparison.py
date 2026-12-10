"""Tests for side-by-side competing-risk estimand interpretation."""
import math

from ma.rwe import make_cohort
from ma.rwe_estimand_comparison import compare_competing_risk_estimands


def test_comparison_reports_three_distinct_estimands_and_analysis_support():
    result = compare_competing_risk_estimands(make_cohort())
    assert result.cause_specific_hr > 0
    assert 0 < result.cause_specific_ci_lower <= result.cause_specific_ci_upper
    assert result.subdistribution_hr > 0
    assert 0 < result.subdistribution_ci_lower <= result.subdistribution_ci_upper
    assert math.isfinite(result.cif_difference_pp)
    assert result.cause_specific_n >= 40
    assert result.fine_gray_n >= 60
    assert result.cif_n >= 10
    assert result.cause_specific_events >= 20
    assert result.fine_gray_events >= 20
    assert result.cif_events > 0


def test_comparison_is_reproducible():
    cohort = make_cohort()
    assert compare_competing_risk_estimands(cohort) == compare_competing_risk_estimands(cohort)
