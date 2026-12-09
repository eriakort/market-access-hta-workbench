"""Exploratory Wald interaction contrasts for subgroup-specific AIPW estimates.

The contrasts compare risk differences from disjoint subgroup fits. They are
approximate and intended for teaching, not confirmatory inference.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import erfc, sqrt

from ma.rwe import Patient
from ma.rwe_heterogeneity import analyse_subgroup_heterogeneity


@dataclass(frozen=True)
class InteractionEstimate:
    dimension: str
    reference_subgroup: str
    comparison_subgroup: str
    reference_rd: float
    comparison_rd: float
    interaction_contrast: float
    standard_error: float
    ci_lower: float
    ci_upper: float
    z_statistic: float
    p_value: float


@dataclass(frozen=True)
class InteractionResult:
    estimates: tuple[InteractionEstimate, ...]
    skipped: tuple[str, ...]


def analyse_aipw_interactions(
    cohort: list[Patient],
    minimum_arm: int = 40,
) -> InteractionResult:
    """Compare subgroup RDs using an independent-strata Wald contrast.

    The contrast is comparison-subgroup RD minus reference-subgroup RD.
    Its SE assumes disjoint subgroup estimates are independent and combines
    their influence-curve SEs. The resulting Wald p-value is approximate.
    """
    subgroup_result = analyse_subgroup_heterogeneity(cohort, minimum_arm=minimum_arm)
    estimates: list[InteractionEstimate] = []
    skipped: list[str] = []
    for dimension, reference, comparison in (
        ("Age", "Under 65", "65 or older"),
        ("Baseline CVD", "No prior CVD", "Prior CVD"),
    ):
        by_label = {
            item.subgroup: item
            for item in subgroup_result.estimates
            if item.dimension == dimension
        }
        first, second = by_label.get(reference), by_label.get(comparison)
        if first is None or second is None:
            skipped.append(f"{dimension}: interaction not estimated because one or both subgroup estimates were suppressed.")
            continue
        contrast = second.risk_difference - first.risk_difference
        se = sqrt(first.standard_error ** 2 + second.standard_error ** 2)
        if not (se > 0.0):
            skipped.append(f"{dimension}: interaction not estimated because the contrast standard error was zero.")
            continue
        z = contrast / se
        p_value = erfc(abs(z) / sqrt(2.0))
        estimates.append(InteractionEstimate(
            dimension=dimension,
            reference_subgroup=reference,
            comparison_subgroup=comparison,
            reference_rd=first.risk_difference,
            comparison_rd=second.risk_difference,
            interaction_contrast=contrast,
            standard_error=se,
            ci_lower=contrast - 1.96 * se,
            ci_upper=contrast + 1.96 * se,
            z_statistic=z,
            p_value=p_value,
        ))
    skipped.extend(subgroup_result.skipped)
    return InteractionResult(tuple(estimates), tuple(skipped))
