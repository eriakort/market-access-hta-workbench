"""Tests for patient-level bootstrap uncertainty in time-varying Fine–Gray models."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_fine_gray_bootstrap import bootstrap_fine_gray_time_varying_treatment


def test_time_varying_fine_gray_bootstrap_is_reproducible_and_reports_all_horizons():
    cohort = make_cohort()
    first = bootstrap_fine_gray_time_varying_treatment(cohort, n_bootstrap=20, seed=731)
    second = bootstrap_fine_gray_time_varying_treatment(cohort, n_bootstrap=20, seed=731)
    assert first == second
    assert [item.day for item in first.estimates] == [90, 180, 365]
    assert first.successful_replicates + first.failed_replicates == 20
    assert first.successful_replicates >= 20
    for item in first.estimates:
        assert item.estimate > 0
        assert 0 < item.ci_lower <= item.ci_upper
        assert item.standard_error_log_sahr >= 0


def test_time_varying_fine_gray_bootstrap_validates_replicate_count():
    with pytest.raises(ValueError, match="at least 20"):
        bootstrap_fine_gray_time_varying_treatment(make_cohort(), n_bootstrap=19)


def test_time_varying_fine_gray_bootstrap_validates_cohort_size():
    with pytest.raises(ValueError, match="At least 60 patients"):
        bootstrap_fine_gray_time_varying_treatment(make_cohort()[:59], n_bootstrap=20)
