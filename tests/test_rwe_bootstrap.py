"""Tests for patient-level bootstrap uncertainty in RWE estimators."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_bootstrap import bootstrap_aipw, bootstrap_ipcw


def test_aipw_bootstrap_is_reproducible_and_covers_point_estimate():
    cohort = make_cohort()
    first = bootstrap_aipw(cohort, n_bootstrap=30, seed=17)
    second = bootstrap_aipw(cohort, n_bootstrap=30, seed=17)
    assert first == second
    assert first.successful_replicates >= 24
    assert first.ci_lower < first.ci_upper
    assert first.ci_lower <= first.estimate <= first.ci_upper


def test_ipcw_bootstrap_reports_uncertainty_and_replicate_counts():
    result = bootstrap_ipcw(make_cohort(), n_bootstrap=30, seed=23)
    assert result.standard_error > 0
    assert result.ci_lower < result.ci_upper
    assert result.successful_replicates + result.failed_replicates == 30


def test_bootstrap_rejects_too_few_replicates():
    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_aipw(make_cohort(), n_bootstrap=10)


def test_bootstrap_rejects_too_small_cohort():
    with pytest.raises(ValueError, match="At least 20"):
        bootstrap_ipcw(make_cohort(10), n_bootstrap=20)
