"""Tests for exploratory subgroup AIPW estimates."""
import pytest

from ma.rwe import make_cohort
from ma.rwe_heterogeneity import analyse_subgroup_heterogeneity


def test_subgroup_estimates_are_separate_and_reproducible():
    cohort = make_cohort()
    first = analyse_subgroup_heterogeneity(cohort)
    second = analyse_subgroup_heterogeneity(cohort)
    assert first == second
    assert len(first.estimates) >= 2
    assert {x.dimension for x in first.estimates} <= {"Age", "Baseline CVD"}
    assert all(x.ci_lower < x.ci_upper for x in first.estimates)
    assert all(x.treated >= 40 and x.comparator >= 40 for x in first.estimates)


def test_small_minimum_arm_is_rejected():
    with pytest.raises(ValueError, match="at least 10"):
        analyse_subgroup_heterogeneity(make_cohort(), minimum_arm=5)


def test_small_cohort_suppresses_unstable_subgroups():
    result = analyse_subgroup_heterogeneity(make_cohort(100), minimum_arm=40)
    assert len(result.estimates) + len(result.skipped) == 4
