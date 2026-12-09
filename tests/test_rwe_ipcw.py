"""Tests for fixed-horizon inverse-probability-of-censoring weighting."""
from dataclasses import replace

import pytest

from ma.rwe import make_cohort
from ma.rwe_ipcw import analyse_ipcw


def test_ipcw_is_reproducible_and_reports_both_arms():
    first = analyse_ipcw(make_cohort())
    assert first == analyse_ipcw(make_cohort())
    assert first.n_treated > 20 and first.n_comparator > 20
    assert first.observed_treated + first.censored_treated == first.n_treated
    assert first.observed_comparator + first.censored_comparator == first.n_comparator


def test_ipcw_returns_finite_risks_and_effective_sample_sizes():
    result = analyse_ipcw(make_cohort())
    assert 0 <= result.risk_treated <= 100
    assert 0 <= result.risk_comparator <= 100
    assert 0 < result.ess_treated <= result.observed_treated
    assert 0 < result.ess_comparator <= result.observed_comparator
    assert result.observation_probability_min > 0
    assert result.observation_probability_max <= 1


def test_ipcw_explains_its_assumptions_and_scope():
    result = analyse_ipcw(make_cohort())
    assert any("fixed-horizon" in warning for warning in result.warnings)
    assert any("conditional independent censoring" in warning for warning in result.warnings)
    assert any("unmeasured confounding" in warning for warning in result.warnings)


def test_ipcw_balance_diagnostics_cover_all_baseline_covariates():
    result = analyse_ipcw(make_cohort())
    assert set(result.balance_before) == {"age", "female", "hba1c", "prior_cvd", "visits"}
    assert set(result.balance_after) == set(result.balance_before)


def test_ipcw_rejects_invalid_trimming():
    with pytest.raises(ValueError, match="trim_quantile"):
        analyse_ipcw(make_cohort(), 0.4)


def test_ipcw_requires_enough_eligible_patients():
    with pytest.raises(ValueError, match="20 eligible"):
        analyse_ipcw(make_cohort(10))


def test_ipcw_detects_no_censoring_in_a_fully_observed_cohort():
    cohort = [
        replace(
            p,
            rx_day=min(p.rx_day, 365) if p.rx_day is not None else None,
            alt_day=min(p.alt_day, 365) if p.alt_day is not None else None,
            end_day=730,
            gap=None,
        )
        for p in make_cohort()
    ]
    result = analyse_ipcw(cohort)
    assert result.censored_treated == 0
    assert result.censored_comparator == 0
    assert result.observation_rate_treated == 100
    assert result.observation_rate_comparator == 100
    assert result.risk_difference == pytest.approx(
        result.risk_treated - result.risk_comparator
    )
