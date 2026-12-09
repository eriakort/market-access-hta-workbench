"""Tests for exploratory AIPW interaction contrasts."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_interactions import analyse_aipw_interactions


def test_interaction_contrasts_are_reproducible_and_well_formed():
    cohort = make_cohort()
    first = analyse_aipw_interactions(cohort)
    second = analyse_aipw_interactions(cohort)
    assert first == second
    assert len(first.estimates) >= 1
    assert {item.dimension for item in first.estimates} <= {"Age", "Baseline CVD"}
    for item in first.estimates:
        assert item.standard_error > 0
        assert item.ci_lower < item.ci_upper
        assert 0 <= item.p_value <= 1
        assert item.interaction_contrast == pytest.approx(
            item.comparison_rd - item.reference_rd
        )


def test_interaction_is_suppressed_when_subgroups_are_too_small():
    result = analyse_aipw_interactions(make_cohort(100), minimum_arm=40)
    assert not result.estimates
    assert result.skipped
