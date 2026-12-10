"""Aalen–Johansen cumulative-incidence analysis for competing events.

The synthetic outcome of interest is MACE; non-MACE death is treated as a
competing event rather than as ordinary independent censoring. Estimates are
unadjusted and descriptive, using a common one-year new-user horizon.
"""
from __future__ import annotations

from dataclasses import dataclass

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


@dataclass(frozen=True)
class CIFPoint:
    day: float
    survival: float
    cif_event: float
    cif_competing: float
    at_risk: int
    events: int
    competing_events: int
    censored: int


@dataclass(frozen=True)
class CIFArm:
    arm: str
    n: int
    events: int
    competing_events: int
    censored: int
    cif_365: float
    competing_cif_365: float
    curve: tuple[CIFPoint, ...]


@dataclass(frozen=True)
class CompetingRiskResult:
    treated: CIFArm
    comparator: CIFArm
    cif_difference_365: float
    competing_cif_difference_365: float
    followup_days: float
    warnings: tuple[str, ...]


def _patient_rows(cohort: list[Patient]) -> list[tuple[int, float, int]]:
    """Return (treatment, observed time, status: 0=censor, 1=MACE, 2=death)."""
    rows: list[tuple[int, float, int]] = []
    for patient in cohort:
        if patient.prior_event:
            continue
        if patient.rx_day is not None:
            index, treatment = patient.rx_day, 1
        elif patient.alt_day is not None:
            index, treatment = patient.alt_day, 0
        else:
            continue
        if index < patient.dx_day or index >= ADMIN_END:
            continue
        if patient.event_day is not None and patient.event_day < index:
            continue
        if patient.competing_event_day is not None and patient.competing_event_day < index:
            continue
        censor_day = min(float(ADMIN_END), float(patient.end_day), index + YEAR)
        if patient.gap:
            gap_start, gap_end = patient.gap
            if gap_start <= index < gap_end:
                continue
            if gap_start > index:
                censor_day = min(censor_day, float(gap_start))
        if censor_day <= index:
            continue
        mace_day = patient.event_day
        death_day = patient.competing_event_day
        if (death_day is not None and index < death_day <= censor_day
                and (mace_day is None or death_day <= mace_day)):
            status, observed_day = 2, float(death_day)
        elif mace_day is not None and index < mace_day <= censor_day:
            status, observed_day = 1, float(mace_day)
        else:
            status, observed_day = 0, censor_day
        duration = observed_day - index
        if duration > 0:
            rows.append((treatment, duration, status))
    return rows


def _aalen_johansen(rows: list[tuple[float, int]], arm: str) -> CIFArm:
    """Estimate cause-specific cumulative incidence with tied events handled jointly."""
    if not rows:
        raise ValueError(f"No eligible patients in the {arm} arm.")
    if any(not isinstance(status, int) or status not in (0, 1, 2)
           or not isinstance(time, (int, float)) or time <= 0
           for time, status in rows):
        raise ValueError("Rows must contain positive follow-up times and statuses 0, 1, or 2.")
    n = len(rows)
    survival = 1.0
    cif_event = 0.0
    cif_competing = 0.0
    curve = [CIFPoint(0.0, 1.0, 0.0, 0.0, n, 0, 0, 0)]
    for time in sorted({item[0] for item in rows}):
        at_risk = sum(1 for observed, _ in rows if observed >= time)
        events = sum(1 for observed, status in rows if observed == time and status == 1)
        competing = sum(1 for observed, status in rows if observed == time and status == 2)
        censored = sum(1 for observed, status in rows if observed == time and status == 0)
        if at_risk <= 0:
            continue
        before = survival
        cif_event += before * events / at_risk
        cif_competing += before * competing / at_risk
        survival *= 1.0 - (events + competing) / at_risk
        curve.append(CIFPoint(float(time), survival, cif_event, cif_competing,
                              at_risk, events, competing, censored))
    last = curve[-1]
    events_total = sum(status == 1 for _, status in rows)
    competing_total = sum(status == 2 for _, status in rows)
    censored_total = sum(status == 0 for _, status in rows)
    return CIFArm(arm, n, events_total, competing_total, censored_total,
                  last.cif_event, last.cif_competing, tuple(curve))


def analyse_competing_risks(cohort: list[Patient] | None = None) -> CompetingRiskResult:
    """Estimate one-year MACE and non-MACE-death cumulative incidence by arm."""
    rows = _patient_rows(cohort if cohort is not None else make_cohort())
    treated_rows = [(time, status) for treatment, time, status in rows if treatment == 1]
    comparator_rows = [(time, status) for treatment, time, status in rows if treatment == 0]
    if len(treated_rows) < 5 or len(comparator_rows) < 5:
        raise ValueError("At least five eligible patients are required in each arm.")
    treated = _aalen_johansen(treated_rows, "Treated")
    comparator = _aalen_johansen(comparator_rows, "Active comparator")
    warnings = (
        "Aalen–Johansen estimates account for the competing event in the cumulative-incidence function; treating death as ordinary censoring would generally overstate the event probability.",
        "These are unadjusted descriptive estimates. Confounding by indication and informative loss of coverage remain; no causal treatment effect is identified.",
        "The synthetic death process is illustrative. Competing-event definitions and ascertainment must be prespecified and clinically validated in real studies.",
        "No covariate adjustment, confidence intervals, cause-specific regression, Fine–Gray regression, or external validation is implemented.",
    )
    return CompetingRiskResult(
        treated, comparator,
        100.0 * (treated.cif_365 - comparator.cif_365),
        100.0 * (treated.competing_cif_365 - comparator.competing_cif_365),
        YEAR, warnings,
    )
