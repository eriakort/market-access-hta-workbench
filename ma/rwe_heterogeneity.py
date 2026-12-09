"""Exploratory treatment-effect heterogeneity using within-subgroup AIPW.

These are descriptive subgroup estimates, not confirmatory interaction tests.
Each subgroup refits propensity and outcome models independently.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ma.rwe import ADMIN_END, YEAR, Patient
from ma.rwe_weighting import analyse_doubly_robust


@dataclass(frozen=True)
class SubgroupEstimate:
    dimension: str
    subgroup: str
    n: int
    treated: int
    comparator: int
    risk_treated: float
    risk_comparator: float
    risk_difference: float
    standard_error: float
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class HeterogeneityResult:
    estimates: tuple[SubgroupEstimate, ...]
    skipped: tuple[str, ...]


def _estimate(
    cohort: list[Patient],
    dimension: str,
    label: str,
    minimum_arm: int,
) -> SubgroupEstimate | None:
    cohort = [p for p in cohort if p.rx_day is not None or p.alt_day is not None]
    if len(cohort) < 2 * minimum_arm:
        return None
    treated = sum(p.rx_day is not None for p in cohort)
    comparator = sum(p.rx_day is None and p.alt_day is not None for p in cohort)
    if min(treated, comparator) < minimum_arm:
        return None
    result = analyse_doubly_robust(cohort)
    return SubgroupEstimate(
        dimension=dimension, subgroup=label, n=len(cohort),
        treated=treated, comparator=comparator,
        risk_treated=result.risk_treated,
        risk_comparator=result.risk_comparator,
        risk_difference=result.risk_difference,
        standard_error=result.standard_error,
        ci_lower=result.ci_lower, ci_upper=result.ci_upper,
    )


def analyse_subgroup_heterogeneity(
    cohort: list[Patient],
    minimum_arm: int = 40,
) -> HeterogeneityResult:
    """Estimate AIPW RDs by age and baseline CVD strata.

    Eligibility mirrors the RWE lab's incident-outcome cohort: prior events
    are excluded. Estimates are suppressed when either arm is too small.
    """
    if minimum_arm < 10:
        raise ValueError("minimum_arm must be at least 10.")
    eligible = []
    for patient in cohort:
        if patient.prior_event:
            continue
        treated = patient.rx_day is not None
        index = patient.rx_day if treated else patient.alt_day
        if index is None:
            continue
        if patient.event_day is not None and patient.event_day < index:
            continue
        if patient.gap and patient.gap[0] < index + YEAR:
            continue
        if min(patient.end_day, ADMIN_END) < index + YEAR:
            continue
        eligible.append(patient)
    definitions: tuple[tuple[str, str, Callable[[Patient], bool]], ...] = (
        ("Age", "Under 65", lambda p: p.age < 65),
        ("Age", "65 or older", lambda p: p.age >= 65),
        ("Baseline CVD", "No prior CVD", lambda p: not p.prior_cvd),
        ("Baseline CVD", "Prior CVD", lambda p: p.prior_cvd),
    )
    estimates: list[SubgroupEstimate] = []
    skipped: list[str] = []
    for dimension, label, predicate in definitions:
        subset = [p for p in eligible if predicate(p)]
        try:
            estimate = _estimate(subset, dimension, label, minimum_arm)
        except ValueError:
            estimate = None
        if estimate is None:
            skipped.append(f"{dimension}: {label} (insufficient arm size or model overlap)")
        else:
            estimates.append(estimate)
    return HeterogeneityResult(tuple(estimates), tuple(skipped))
