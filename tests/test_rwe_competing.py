"""Tests for Aalen–Johansen competing-risk cumulative incidence."""
from dataclasses import replace

import pytest

from ma.rwe import make_cohort
from ma.rwe_competing import _aalen_johansen, _patient_rows, analyse_competing_risks


def test_aalen_johansen_handles_tied_causes_and_censors():
    # At day 1, one of five has each event type; at day 2 one is censored;
    # at day 3 the two remaining patients experience one event of each type.
    result = _aalen_johansen(
        [(1.0, 1), (1.0, 2), (2.0, 0), (3.0, 1), (3.0, 2)],
        "Test arm",
    )
    assert result.n == 5
    assert result.events == 2
    assert result.competing_events == 2
    assert result.censored == 1
    assert result.cif_365 == pytest.approx(0.5)
    assert result.competing_cif_365 == pytest.approx(0.5)
    assert result.curve[-1].survival == pytest.approx(0.0)
    assert result.cif_365 + result.competing_cif_365 + result.curve[-1].survival == pytest.approx(1.0)


def test_aalen_johansen_rejects_invalid_rows():
    with pytest.raises(ValueError, match="positive follow-up"):
        _aalen_johansen([(0.0, 1)], "Test arm")
    with pytest.raises(ValueError, match="statuses"):
        _aalen_johansen([(1.0, 3)], "Test arm")


def test_patient_rows_excludes_death_before_index_and_uses_first_event():
    cohort = make_cohort(100, seed=77)
    patient = next(p for p in cohort if p.rx_day is not None and not p.prior_event)
    alive = replace(patient, event_day=None, competing_event_day=patient.rx_day - 1)
    target_first = replace(patient, event_day=patient.rx_day + 20,
                           competing_event_day=patient.rx_day + 30)
    death_first = replace(patient, event_day=patient.rx_day + 30,
                          competing_event_day=patient.rx_day + 20)
    rows = _patient_rows([alive, target_first, death_first])
    assert len(rows) == 2
    assert sorted(status for _, _, status in rows) == [1, 2]


def test_competing_risk_analysis_is_reproducible_and_bounded():
    first = analyse_competing_risks(make_cohort())
    second = analyse_competing_risks(make_cohort())
    assert first == second
    for arm in (first.treated, first.comparator):
        assert arm.n >= 5
        assert arm.events + arm.competing_events + arm.censored == arm.n
        assert 0 <= arm.cif_365 <= 1
        assert 0 <= arm.competing_cif_365 <= 1
        assert arm.cif_365 + arm.competing_cif_365 <= 1 + 1e-12
    assert first.followup_days == 365
    assert any("unadjusted" in warning for warning in first.warnings)


def test_competing_risk_analysis_rejects_small_arm():
    with pytest.raises(ValueError, match="five eligible"):
        analyse_competing_risks(make_cohort(10))
