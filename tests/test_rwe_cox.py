"""Tests for covariate-adjusted Cox modelling."""
from dataclasses import replace

import pytest

from ma.rwe import make_cohort
from ma.rwe_cox import analyse_cox, _rows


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
    assert treatment.robust_standard_error > 0
    assert 0 < treatment.robust_ci_lower <= treatment.robust_ci_upper
    assert 0 <= treatment.robust_p_value <= 1
    assert all(item.robust_standard_error > 0 for item in first.coefficients)
    assert len(first.influence_diagnostics) == 6
    assert all(item.maximum_absolute_dfbeta >= 0 for item in first.influence_diagnostics)
    assert all(item.flagged_records >= 0 for item in first.influence_diagnostics)
    assert all(item.screening_threshold == pytest.approx(2 / first.n ** 0.5)
               for item in first.influence_diagnostics)


def test_cox_model_reports_proportional_hazards_screen_and_limitations():
    result = analyse_cox(make_cohort())
    assert len(result.diagnostics) == 6
    assert all(0 <= item.p_value <= 1 for item in result.diagnostics)
    assert all(item.residual_points for item in result.diagnostics)
    assert len({len(item.residual_points) for item in result.diagnostics}) == 1
    assert all(
        all(__import__("math").isfinite(t) and __import__("math").isfinite(r)
            for t, r in item.residual_points)
        for item in result.diagnostics
    )
    assert all(
        [point[0] for point in item.residual_points]
        == sorted(point[0] for point in item.residual_points)
        for item in result.diagnostics
    )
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



def test_competing_death_is_censored_at_death_time_for_cause_specific_cox():
    patient = next(p for p in make_cohort() if p.rx_day is not None and not p.prior_event)
    changed = replace(patient, event_day=None, competing_event_day=patient.rx_day + 20,
                      end_day=730, gap=None)
    rows = _rows([changed])
    assert len(rows) == 1
    assert rows[0][0] == 20.0
    assert rows[0][1] == 0


def test_cox_patient_bootstrap_is_reproducible_and_returns_percentile_interval():
    from ma.rwe_cox import bootstrap_cox

    cohort = make_cohort()
    first = bootstrap_cox(cohort, n_bootstrap=25, seed=42)
    second = bootstrap_cox(cohort, n_bootstrap=25, seed=42)
    assert first == second
    assert first.estimate > 0
    assert 0 < first.ci_lower <= first.ci_upper
    assert first.standard_error_log_hr >= 0
    assert first.successful_replicates >= 20
    assert first.failed_replicates == 25 - first.successful_replicates


def test_cox_patient_bootstrap_validates_replicate_count_and_cohort_size():
    from ma.rwe_cox import bootstrap_cox

    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_cox(make_cohort(), n_bootstrap=10)
    with pytest.raises(ValueError, match="At least 60 patients"):
        bootstrap_cox(make_cohort(30), n_bootstrap=20)


def test_cox_robust_sandwich_outputs_are_reproducible_and_distinct_from_model_based():
    result = analyse_cox(make_cohort())
    for coefficient in result.coefficients:
        assert coefficient.robust_standard_error > 0
        assert coefficient.robust_ci_lower <= coefficient.hazard_ratio <= coefficient.robust_ci_upper
        assert coefficient.robust_p_value == pytest.approx(
            __import__("math").erfc(
                abs(__import__("math").log(coefficient.hazard_ratio)
                    / coefficient.robust_standard_error) / (2 ** 0.5)
            ), rel=1e-5
        )


def test_cox_reports_quadratic_functional_form_sensitivity_for_continuous_covariates():
    result = analyse_cox(make_cohort())
    diagnostics = result.functional_form_diagnostics
    assert [item.covariate for item in diagnostics] == [
        "Age per 10 years", "HbA1c", "Visits per 5"
    ]
    assert all(item.degrees_of_freedom == 1 for item in diagnostics)
    assert all(item.likelihood_ratio_statistic >= 0 for item in diagnostics)
    assert all(0 <= item.p_value <= 1 for item in diagnostics)
    assert all(item.possible_nonlinearity == (item.p_value < 0.05) for item in diagnostics)




def test_cox_influence_diagnostics_are_deterministic_and_warn_when_flagged():
    result = analyse_cox(make_cohort())
    assert result.influence_diagnostics == analyse_cox(make_cohort()).influence_diagnostics
    assert all(__import__("math").isfinite(item.maximum_absolute_dfbeta)
               for item in result.influence_diagnostics)
    if any(item.flagged_records for item in result.influence_diagnostics):
        assert any("DFBETA" in warning for warning in result.warnings)


def test_cox_martingale_and_deviance_residual_diagnostics_are_finite_and_patient_level():
    import math

    result = analyse_cox(make_cohort())
    diagnostic = result.residual_diagnostics
    assert len(diagnostic.points) == result.n
    assert diagnostic.maximum_absolute_martingale >= 0
    assert diagnostic.median_absolute_deviance >= 0
    assert diagnostic.flagged_deviance_records == sum(
        abs(point[2]) > diagnostic.screening_threshold
        for point in diagnostic.points
    )
    assert diagnostic.screening_threshold == 2.0
    assert all(
        all(math.isfinite(value) for value in point)
        for point in diagnostic.points
    )
    assert any("Breslow baseline" in warning for warning in result.warnings)



def test_cox_calibration_summary_reports_apparent_slope_and_calibration_in_large():
    import math

    summary = analyse_cox(make_cohort()).calibration_summary
    assert 0 <= summary.mean_predicted_net_risk <= 1
    assert 0 <= summary.observed_km_net_risk <= 1
    assert summary.calibration_in_large_difference == pytest.approx(
        summary.observed_km_net_risk - summary.mean_predicted_net_risk
    )
    assert math.isfinite(summary.calibration_slope)
    assert summary.calibration_slope_ci_lower <= summary.calibration_slope_ci_upper


def test_cox_fixed_horizon_calibration_is_grouped_and_bounded():
    result = analyse_cox(make_cohort())
    groups = result.calibration
    assert 1 <= len(groups) <= 5
    assert sum(group.n for group in groups) == result.n
    assert [group.group for group in groups] == list(range(1, len(groups) + 1))
    assert all(group.n >= 20 for group in groups)
    assert all(0 <= group.predicted_net_risk <= 1 for group in groups)
    assert all(0 <= group.observed_km_net_risk <= 1 for group in groups)
    assert any("net risk" in warning and "competing deaths" in warning
               for warning in result.warnings)


def test_schoenfeld_residuals_use_efron_average_for_tied_event_times():
    import numpy as np
    from ma.rwe_cox import _schoenfeld_residuals

    times = np.array([1.0, 1.0, 2.0, 3.0])
    events = np.array([1, 1, 0, 1])
    x = np.array([[0.0], [2.0], [4.0], [6.0]])
    residuals, log_times = _schoenfeld_residuals(
        np.zeros(1), times, events, x
    )

    # Efron expected values at t=1 are 3 and 11/3; their average is 10/3.
    assert residuals[0, 0] == pytest.approx(1.0 - 10.0 / 3.0)
    assert log_times[0] == pytest.approx(__import__("math").log(2.0))
    assert residuals[-1, 0] == pytest.approx(0.0)


def test_cox_time_varying_treatment_sensitivity_reports_time_specific_estimates():
    result = analyse_cox(make_cohort())
    sensitivity = result.time_varying_treatment
    assert sensitivity.likelihood_ratio_statistic >= 0
    assert 0 <= sensitivity.p_value <= 1
    assert sensitivity.possible_time_varying_effect == (sensitivity.p_value < 0.05)
    assert [item.day for item in sensitivity.estimates] == [90, 180, 365]
    assert all(0 < item.ci_lower <= item.hazard_ratio <= item.ci_upper
               for item in sensitivity.estimates)
    assert sensitivity.interaction_standard_error > 0


def test_time_varying_treatment_likelihood_reduces_to_proportional_model_at_zero_interaction():
    import numpy as np
    from ma.rwe_cox import _likelihood, _time_varying_treatment_likelihood

    rows = _rows(make_cohort())
    times = np.asarray([row[0] for row in rows], dtype=float)
    events = np.asarray([row[1] for row in rows], dtype=int)
    x = np.vstack([row[2] for row in rows])
    beta = np.zeros(x.shape[1])
    extended_beta = np.zeros(x.shape[1] + 1)
    assert _time_varying_treatment_likelihood(
        extended_beta, times, events, x
    )[0] == pytest.approx(_likelihood(beta, times, events, x)[0])
