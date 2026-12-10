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
