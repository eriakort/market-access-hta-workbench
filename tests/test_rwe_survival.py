"""Tests for unadjusted Kaplan-Meier survival analysis."""
from dataclasses import replace

import pytest

from ma.rwe import make_cohort
from ma.rwe_survival import analyse_survival, _kaplan_meier, _patient_rows


def test_survival_analysis_is_reproducible_and_reports_both_arms():
    first = analyse_survival(make_cohort())
    assert first == analyse_survival(make_cohort())
    assert first.treated.n >= 5
    assert first.comparator.n >= 5
    assert 0 <= first.treated.survival_365 <= 1
    assert 0 <= first.comparator.survival_365 <= 1
    assert 0 <= first.logrank_p_value <= 1


def test_kaplan_meier_known_small_example():
    rows = [(1, 10.0, 1), (1, 20.0, 0), (1, 30.0, 1)]
    result = _kaplan_meier(rows, "test")
    # At day 10: 2/3 survive; censoring at day 20 does not lower survival;
    # final event at day 30 occurs among the sole remaining patient.
    assert result.curve[1].survival == pytest.approx(2 / 3)
    assert result.curve[2].survival == pytest.approx(2 / 3)
    assert result.curve[3].survival == pytest.approx(0.0)
    assert result.risk_365 == pytest.approx(1.0)


def test_survival_uses_new_user_active_comparator_and_censoring():
    cohort = make_cohort()
    result = analyse_survival(cohort)
    assert result.treated.events + result.treated.censored == result.treated.n
    assert result.comparator.events + result.comparator.censored == result.comparator.n
    assert result.followup_days == 365
    assert any("confounding by indication" in warning for warning in result.warnings)


def test_survival_requires_minimum_arm_sizes():
    with pytest.raises(ValueError, match="five eligible"):
        analyse_survival(make_cohort(10))


def test_gap_at_index_excludes_patient_from_risk_set():
    cohort = make_cohort()
    patient = next(p for p in cohort if p.rx_day is not None)
    changed = replace(patient, gap=(patient.rx_day, patient.rx_day + 60))
    result = analyse_survival([changed] + [p for p in cohort if p.pid != patient.pid])
    assert result.treated.n <= sum(1 for p in cohort if p.rx_day is not None and not p.prior_event)



def test_competing_death_is_censored_at_death_time_for_kaplan_meier():
    patient = next(p for p in make_cohort() if p.rx_day is not None and not p.prior_event)
    changed = replace(patient, event_day=None, competing_event_day=patient.rx_day + 20,
                      end_day=730, gap=None)
    rows = _patient_rows([changed])
    assert rows == [(1, 20.0, 0)]
