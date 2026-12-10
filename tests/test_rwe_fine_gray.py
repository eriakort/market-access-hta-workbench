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



def test_fine_gray_standardized_absolute_risks_are_valid_and_reproducible():
    from ma.rwe_fine_gray import standardize_fine_gray_risks

    cohort = make_cohort()
    first = standardize_fine_gray_risks(cohort)
    assert first == standardize_fine_gray_risks(cohort)
    assert first.n >= 60
    assert first.horizon_days == 365
    assert 0.0 <= first.treated_risk <= 1.0
    assert 0.0 <= first.comparator_risk <= 1.0
    assert first.risk_difference == pytest.approx(first.treated_risk - first.comparator_risk)
    assert first.baseline_cumulative_subdistribution_hazard >= 0.0


def test_fine_gray_standardized_risks_reject_invalid_horizon():
    from ma.rwe_fine_gray import standardize_fine_gray_risks

    with pytest.raises(ValueError, match="positive"):
        standardize_fine_gray_risks(make_cohort(), horizon_days=0)


def test_standardized_fine_gray_bootstrap_is_reproducible():
    from ma.rwe_fine_gray import bootstrap_standardized_fine_gray_risks

    cohort = make_cohort()
    first = bootstrap_standardized_fine_gray_risks(cohort, n_bootstrap=20, seed=71)
    second = bootstrap_standardized_fine_gray_risks(cohort, n_bootstrap=20, seed=71)
    assert first == second
    assert first.successful_replicates >= 20
    assert first.failed_replicates == 20 - first.successful_replicates
    for lower, upper in (
        (first.treated_ci_lower, first.treated_ci_upper),
        (first.comparator_ci_lower, first.comparator_ci_upper),
        (first.risk_difference_ci_lower, first.risk_difference_ci_upper),
    ):
        assert lower <= upper
    assert first.treated_standard_error >= 0
    assert first.comparator_standard_error >= 0
    assert first.risk_difference_standard_error >= 0


def test_standardized_fine_gray_bootstrap_validates_inputs():
    from ma.rwe_fine_gray import bootstrap_standardized_fine_gray_risks

    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_standardized_fine_gray_risks(make_cohort(), n_bootstrap=19)
    with pytest.raises(ValueError, match="At least 60"):
        bootstrap_standardized_fine_gray_risks(make_cohort(10), n_bootstrap=20)
    with pytest.raises(ValueError, match="positive"):
        bootstrap_standardized_fine_gray_risks(make_cohort(), horizon_days=0, n_bootstrap=20)



def test_fine_gray_time_varying_treatment_returns_time_specific_estimates():
    from ma.rwe_fine_gray import analyse_fine_gray_time_varying_treatment

    result = analyse_fine_gray_time_varying_treatment(make_cohort())
    assert result.converged
    assert result.n >= 60
    assert result.mace_events >= 20
    assert result.iterations > 0
    assert result.likelihood_ratio_statistic >= 0
    assert 0 <= result.likelihood_ratio_p_value <= 1
    assert [item.day for item in result.estimates] == [90, 180, 365]
    for item in result.estimates:
        assert 0 < item.ci_lower <= item.subdistribution_hazard_ratio <= item.ci_upper
    assert any("not a global test" in warning for warning in result.warnings)


def test_fine_gray_time_varying_treatment_validates_cohort_size():
    from ma.rwe_fine_gray import analyse_fine_gray_time_varying_treatment

    with pytest.raises(ValueError, match="60 eligible"):
        analyse_fine_gray_time_varying_treatment(make_cohort(10))



def test_fine_gray_influence_diagnostics_are_deterministic_and_bounded():
    import math

    first = analyse_fine_gray(make_cohort())
    second = analyse_fine_gray(make_cohort())
    assert first.influence_diagnostics == second.influence_diagnostics
    assert len(first.influence_diagnostics) == len(first.coefficients) == 6
    assert all(item.maximum_absolute_dfbeta >= 0 for item in first.influence_diagnostics)
    assert all(math.isfinite(item.maximum_absolute_dfbeta)
               for item in first.influence_diagnostics)
    assert all(item.flagged_records >= 0 for item in first.influence_diagnostics)
    assert all(item.screening_threshold == pytest.approx(2 / first.n ** 0.5)
               for item in first.influence_diagnostics)
    if any(item.flagged_records for item in first.influence_diagnostics):
        assert any("DFBETA" in warning for warning in first.warnings)


def test_fine_gray_patient_score_residuals_sum_to_partial_likelihood_score():
    import numpy as np
    from ma.rwe_fine_gray import (
        _censor_survival, _likelihood, _rows, _score_residuals,
    )

    rows = _rows(make_cohort())
    times = np.asarray([row[0] for row in rows], dtype=float)
    status = np.asarray([row[1] for row in rows], dtype=int)
    x = np.vstack([row[2] for row in rows])
    censor_g = _censor_survival(times, status)
    censor_times = sorted(censor_g)
    beta = np.zeros(x.shape[1])
    score = _score_residuals(beta, times, status, x, censor_times, censor_g)
    expected = _likelihood(beta, times, status, x, censor_times, censor_g)[1]
    assert score.shape == x.shape
    assert np.all(np.isfinite(score))
    assert np.sum(score, axis=0) == pytest.approx(expected)
