"""Tests for bootstrap uncertainty around competing-risk CIF estimates."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_competing import analyse_competing_risks, bootstrap_competing_risks


def test_competing_risk_bootstrap_is_reproducible_and_returns_percentile_interval():
    cohort = make_cohort()
    first = bootstrap_competing_risks(cohort, n_bootstrap=30, seed=41)
    second = bootstrap_competing_risks(cohort, n_bootstrap=30, seed=41)
    assert first == second
    assert first.estimate == pytest.approx(analyse_competing_risks(cohort).cif_difference_365)
    assert first.ci_lower < first.ci_upper
    assert first.standard_error > 0
    assert first.successful_replicates >= 24
    assert first.successful_replicates + first.failed_replicates == 30


def test_competing_risk_bootstrap_rejects_too_few_replicates():
    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_competing_risks(make_cohort(), n_bootstrap=10)


def test_competing_risk_bootstrap_rejects_too_small_cohort():
    with pytest.raises(ValueError, match="At least 20"):
        bootstrap_competing_risks(make_cohort(10), n_bootstrap=20)
