"""Tests for IPTW and augmented inverse-probability weighting."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_weighting import analyse_doubly_robust, analyse_iptw


def test_iptw_is_reproducible_and_populates_both_arms():
    first = analyse_iptw(make_cohort())
    second = analyse_iptw(make_cohort())
    assert first == second
    assert first.n_treated > 20
    assert first.n_comparator > 20
    assert 0 <= first.risk_treated <= 100
    assert 0 <= first.risk_comparator <= 100


def test_iptw_reports_balance_and_effective_sample_size():
    result = analyse_iptw(make_cohort())
    assert set(result.balance_before) == {"age", "female", "hba1c", "prior_cvd", "visits"}
    assert set(result.balance_after) == set(result.balance_before)
    assert result.ess_treated <= result.n_treated + 1e-8
    assert result.ess_comparator <= result.n_comparator + 1e-8
    assert result.max_abs_smd_before >= 0
    assert result.max_abs_smd_after >= 0


def test_iptw_exposes_unmeasured_confounding_and_followup_limits():
    result = analyse_iptw(make_cohort())
    assert any("unmeasured confounding" in item for item in result.warnings)
    assert any("Complete-follow-up" in item for item in result.warnings)


@pytest.mark.parametrize("quantile", [0.49, 1.01, 0])
def test_invalid_weight_trimming_is_rejected(quantile):
    with pytest.raises(ValueError):
        analyse_iptw(make_cohort(), trim_quantile=quantile)


def test_small_cohort_fails_with_clear_message():
    with pytest.raises(ValueError, match="20 eligible"):
        analyse_iptw(make_cohort(10))


def test_aipw_is_reproducible_and_returns_finite_confidence_interval():
    first = analyse_doubly_robust(make_cohort())
    second = analyse_doubly_robust(make_cohort())
    assert first == second
    assert first.n == first.n_treated + first.n_comparator
    assert first.n_treated > 0 and first.n_comparator > 0
    assert first.ci_lower <= first.risk_difference <= first.ci_upper
    assert first.standard_error >= 0
    assert all(map(lambda x: x == x and abs(x) < 1e6,
                   [first.risk_treated, first.risk_comparator, first.risk_difference,
                    first.standard_error, first.ci_lower, first.ci_upper]))


def test_aipw_explains_double_robustness_and_assumptions():
    result = analyse_doubly_robust(make_cohort())
    assert any("Double robustness" in item for item in result.warnings)
    assert any("unmeasured confounding" in item for item in result.warnings)


def test_aipw_rejects_tiny_cohort():
    with pytest.raises(ValueError, match="20 eligible"):
        analyse_doubly_robust(make_cohort(10))
