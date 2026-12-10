"""Tests for covariate-adjusted Fine–Gray competing-risk regression."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_fine_gray import analyse_fine_gray


def test_fine_gray_is_reproducible_and_reports_competing_events():
    first = analyse_fine_gray(make_cohort())
    assert first == analyse_fine_gray(make_cohort())
    assert first.n >= 60
    assert first.mace_events >= 20
    assert first.competing_deaths > 0
    assert first.censored >= 0


def test_fine_gray_returns_finite_adjusted_coefficients_and_interval():
    result = analyse_fine_gray(make_cohort())
    assert result.converged
    assert len(result.coefficients) == 6
    treatment = result.coefficients[0]
    assert treatment.covariate == "Treatment"
    assert treatment.ci_lower <= treatment.subdistribution_hazard_ratio <= treatment.ci_upper
    for item in result.coefficients:
        assert 0 < item.subdistribution_hazard_ratio < float("inf")
        assert 0 < item.ci_lower <= item.ci_upper
        assert 0 <= item.p_value <= 1


def test_fine_gray_explains_estimand_and_limitations():
    result = analyse_fine_gray(make_cohort())
    assert any("not a risk ratio" in warning for warning in result.warnings)
    assert any("Aalen–Johansen" in warning for warning in result.warnings)
    assert any("synthetic cohort" in warning for warning in result.warnings)
    assert result.treatment_mace_events > 0
    assert result.comparator_mace_events > 0


def test_fine_gray_rejects_small_cohort():
    with pytest.raises(ValueError, match="60 eligible"):
        analyse_fine_gray(make_cohort(10))



def test_fine_gray_bootstrap_is_reproducible_and_reports_percentile_interval():
    from ma.rwe_fine_gray import bootstrap_fine_gray

    cohort = make_cohort()
    first = bootstrap_fine_gray(cohort, n_bootstrap=20, seed=91)
    second = bootstrap_fine_gray(cohort, n_bootstrap=20, seed=91)
    assert first == second
    assert first.estimate > 0
    assert 0 < first.ci_lower <= first.ci_upper
    assert first.standard_error_log_sahr >= 0
    assert first.successful_replicates >= 20
    assert first.failed_replicates == 20 - first.successful_replicates


def test_fine_gray_bootstrap_validates_replicate_count_and_cohort_size():
    from ma.rwe_fine_gray import bootstrap_fine_gray

    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_fine_gray(make_cohort(), n_bootstrap=19)
    with pytest.raises(ValueError, match="At least 60"):
        bootstrap_fine_gray(make_cohort(10), n_bootstrap=20)
