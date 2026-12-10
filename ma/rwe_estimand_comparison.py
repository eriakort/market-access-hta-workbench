"""Side-by-side interpretation of competing-risk estimands in the RWE lab."""
from __future__ import annotations

from dataclasses import dataclass

from ma.rwe import Patient, make_cohort
from ma.rwe_cox import analyse_cox
from ma.rwe_fine_gray import analyse_fine_gray
from ma.rwe_competing import analyse_competing_risks


@dataclass(frozen=True)
class CompetingRiskEstimandComparison:
    cause_specific_hr: float
    cause_specific_ci_lower: float
    cause_specific_ci_upper: float
    cause_specific_n: int
    cause_specific_events: int
    subdistribution_hr: float
    subdistribution_ci_lower: float
    subdistribution_ci_upper: float
    fine_gray_n: int
    fine_gray_events: int
    cif_difference_pp: float
    cif_n: int
    cif_events: int


def compare_competing_risk_estimands(
    cohort: list[Patient] | None = None,
) -> CompetingRiskEstimandComparison:
    """Return three deliberately distinct competing-risk estimands.

    The Cox model estimates a cause-specific hazard ratio, Fine–Gray estimates
    a subdistribution hazard ratio, and Aalen–Johansen estimates an unadjusted
    absolute CIF difference. Their analysis populations and adjustment differ;
    the result is for interpretation, not a common-effect comparison.
    """
    patients = cohort if cohort is not None else make_cohort()
    cox = analyse_cox(patients)
    fine_gray = analyse_fine_gray(patients)
    cif = analyse_competing_risks(patients)
    cause_specific = cox.coefficients[0]
    return CompetingRiskEstimandComparison(
        cause_specific_hr=cause_specific.hazard_ratio,
        cause_specific_ci_lower=cause_specific.ci_lower,
        cause_specific_ci_upper=cause_specific.ci_upper,
        cause_specific_n=cox.n,
        cause_specific_events=cox.events,
        subdistribution_hr=fine_gray.treatment_sahr,
        subdistribution_ci_lower=fine_gray.treatment_ci_lower,
        subdistribution_ci_upper=fine_gray.treatment_ci_upper,
        fine_gray_n=fine_gray.n,
        fine_gray_events=fine_gray.mace_events,
        cif_difference_pp=cif.cif_difference_365,
        cif_n=cif.treated.n + cif.comparator.n,
        cif_events=cif.treated.events + cif.comparator.events,
    )
