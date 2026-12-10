"""Kaplan-Meier and log-rank time-to-event analysis for the synthetic RWE cohort.

This is an unadjusted, descriptive teaching analysis. It uses a common
one-year horizon from each patient's new-user index date and censors at
administrative end, loss of observable coverage, or the horizon.
"""
from __future__ import annotations

from dataclasses import dataclass

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


@dataclass(frozen=True)
class SurvivalPoint:
    day: float
    survival: float
    at_risk: int
    events: int
    censored: int


@dataclass(frozen=True)
class SurvivalArm:
    arm: str
    n: int
    events: int
    censored: int
    survival_365: float
    risk_365: float
    rmst_days: float
    curve: tuple[SurvivalPoint, ...]


@dataclass(frozen=True)
class SurvivalResult:
    treated: SurvivalArm
    comparator: SurvivalArm
    survival_difference_365: float
    risk_difference_365: float
    rmst_difference_days: float
    logrank_chi_square: float
    logrank_p_value: float
    followup_days: float
    warnings: tuple[str, ...]


def _patient_rows(cohort: list[Patient]) -> list[tuple[int, float, int]]:
    """Return (treatment, observed time, event indicator) for eligible new users."""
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
        if patient.competing_event_day is not None and patient.competing_event_day <= index:
            continue
        censor_day = min(float(ADMIN_END), float(patient.end_day), index + YEAR)
        if patient.competing_event_day is not None:
            censor_day = min(censor_day, float(patient.competing_event_day))
        if patient.gap:
            gap_start, gap_end = patient.gap
            if gap_start <= index < gap_end:
                continue
            if gap_start > index:
                censor_day = min(censor_day, float(gap_start))
        if censor_day <= index:
            continue
        event = int(
            patient.event_day is not None
            and index <= patient.event_day <= censor_day
            and (patient.competing_event_day is None
                 or patient.event_day < patient.competing_event_day)
        )
        observed_day = float(patient.event_day) if event else censor_day
        duration = observed_day - index
        if duration <= 0:
            continue
        rows.append((treatment, duration, event))
    return rows


def _kaplan_meier(rows: list[tuple[int, float, int]], arm: str) -> SurvivalArm:
    n = len(rows)
    if n == 0:
        raise ValueError(f"No eligible patients in the {arm} arm.")
    event_times = sorted({time for time, event in ((r[1], r[2]) for r in rows) if event})
    survival = 1.0
    at_risk = n
    curve = [SurvivalPoint(0.0, 1.0, n, 0, 0)]
    previous = 0.0
    rmst = 0.0
    for time in sorted({r[1] for r in rows}):
        rmst += survival * (time - previous)
        events = sum(1 for _, t, e in rows if t == time and e)
        censored = sum(1 for _, t, e in rows if t == time and not e)
        if events:
            survival *= 1.0 - events / at_risk
        curve.append(SurvivalPoint(float(time), survival, at_risk, events, censored))
        at_risk -= events + censored
        previous = time
    if previous < YEAR:
        rmst += survival * (YEAR - previous)
    survival_365 = 1.0
    for point in curve:
        if point.day <= YEAR:
            survival_365 = point.survival
    events_total = sum(r[2] for r in rows)
    return SurvivalArm(
        arm=arm, n=n, events=events_total, censored=n - events_total,
        survival_365=survival_365, risk_365=1.0 - survival_365,
        rmst_days=rmst, curve=tuple(curve),
    )


def _logrank(
    treated: list[tuple[int, float, int]],
    comparator: list[tuple[int, float, int]],
) -> tuple[float, float]:
    event_times = sorted({t for _, t, e in treated + comparator if e})
    observed_minus_expected = 0.0
    variance = 0.0
    for time in event_times:
        n_t = sum(1 for _, t, _ in treated if t >= time)
        n_c = sum(1 for _, t, _ in comparator if t >= time)
        d_t = sum(1 for _, t, e in treated if t == time and e)
        d_c = sum(1 for _, t, e in comparator if t == time and e)
        n, d = n_t + n_c, d_t + d_c
        if n <= 1 or d == 0:
            continue
        observed_minus_expected += d_t - d * n_t / n
        variance += n_t * n_c * d * (n - d) / (n * n * (n - 1))
    if variance <= 0:
        return 0.0, 1.0
    chi_square = observed_minus_expected ** 2 / variance
    # Survival function for chi-square with one degree of freedom.
    p_value = __import__("math").erfc((chi_square / 2.0) ** 0.5)
    return chi_square, p_value


def analyse_survival(cohort: list[Patient] | None = None) -> SurvivalResult:
    """Estimate unadjusted one-year KM curves, RMST and log-rank comparison."""
    rows = _patient_rows(cohort if cohort is not None else make_cohort())
    treated_rows = [r for r in rows if r[0] == 1]
    comparator_rows = [r for r in rows if r[0] == 0]
    if len(treated_rows) < 5 or len(comparator_rows) < 5:
        raise ValueError("At least five eligible patients are required in each arm.")
    treated = _kaplan_meier(treated_rows, "Treated")
    comparator = _kaplan_meier(comparator_rows, "Active comparator")
    chi_square, p_value = _logrank(treated_rows, comparator_rows)
    warnings = (
        "These are unadjusted Kaplan–Meier estimates; treatment groups are not exchangeable and confounding by indication remains.",
        "The log-rank test is an unadjusted global comparison and does not estimate a causal treatment effect.",
        "Independent, non-informative censoring within each arm is required; the synthetic cohort deliberately violates simple assumptions through health-related disenrolment.",
        "MACE is analysed as a cause-specific event; non-MACE death is censored at its occurrence. These Kaplan–Meier estimates are not the real-world cumulative incidence in the presence of competing death.",
        "The cohort is synthetic and illustrative, not clinical evidence.",
    )
    return SurvivalResult(
        treated=treated, comparator=comparator,
        survival_difference_365=100.0 * (treated.survival_365 - comparator.survival_365),
        risk_difference_365=100.0 * (treated.risk_365 - comparator.risk_365),
        rmst_difference_days=treated.rmst_days - comparator.rmst_days,
        logrank_chi_square=chi_square, logrank_p_value=p_value,
        followup_days=YEAR, warnings=warnings,
    )
