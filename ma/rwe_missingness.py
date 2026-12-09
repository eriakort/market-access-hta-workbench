"""Pattern-mixture sensitivity analysis for incomplete one-year outcomes.

This educational analysis retains eligible new users whose outcome is not
fully observed and makes the missing-outcome assumptions explicit. It is not
an IPCW estimator and does not identify outcomes missing not at random.
"""
from __future__ import annotations

from dataclasses import dataclass

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


@dataclass(frozen=True)
class MissingOutcomeResult:
    n_treated: int
    n_comparator: int
    observed_treated: int
    observed_comparator: int
    events_treated: int
    events_comparator: int
    missing_treated: int
    missing_comparator: int
    complete_case_risk_treated: float
    complete_case_risk_comparator: float
    assumed_missing_risk_treated: float
    assumed_missing_risk_comparator: float
    risk_treated: float
    risk_comparator: float
    risk_difference: float
    rd_lower_bound: float
    rd_upper_bound: float


def analyse_missing_outcomes(
    cohort: list[Patient] | None = None,
    assumed_missing_risk_treated: float | None = None,
    assumed_missing_risk_comparator: float | None = None,
) -> MissingOutcomeResult:
    """Estimate arm risks under explicit event-risk assumptions for missing outcomes.

    Assumed risks are proportions (0 to 1). Patients with an event observed
    before loss of coverage retain that event; patients event-free at the
    one-year horizon retain a zero. Only outcomes lost before the horizon are
    assigned the user-specified missing-outcome risk.
    """
    for name, value in (
        ("assumed_missing_risk_treated", assumed_missing_risk_treated),
        ("assumed_missing_risk_comparator", assumed_missing_risk_comparator),
    ):
        if value is not None and not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 1.")

    patients = cohort if cohort is not None else make_cohort()
    arms = {
        1: {"n": 0, "observed": 0, "events": 0, "missing": 0},
        0: {"n": 0, "observed": 0, "events": 0, "missing": 0},
    }
    for patient in patients:
        if patient.prior_event:
            continue
        treated = patient.rx_day is not None
        index = patient.rx_day if treated else patient.alt_day
        if index is None:
            continue
        if patient.event_day is not None and patient.event_day < index:
            continue
        if min(patient.end_day, ADMIN_END) <= index:
            continue
        if patient.gap is not None and patient.gap[0] <= index < patient.gap[1]:
            continue

        horizon = index + YEAR
        loss_day = min(patient.end_day, ADMIN_END)
        if patient.gap is not None and patient.gap[1] > index and patient.gap[0] <= horizon:
            loss_day = min(loss_day, max(index, patient.gap[0]))

        arm = arms[int(treated)]
        arm["n"] += 1
        event_observed = (
            patient.event_day is not None
            and index <= patient.event_day <= horizon
            and patient.event_day <= loss_day
        )
        if event_observed:
            arm["observed"] += 1
            arm["events"] += 1
        elif loss_day < horizon:
            arm["missing"] += 1
        else:
            arm["observed"] += 1

    if arms[1]["n"] < 5 or arms[0]["n"] < 5:
        raise ValueError("At least five eligible patients are required in each treatment arm.")

    cc1 = arms[1]["events"] / arms[1]["observed"] if arms[1]["observed"] else 0.0
    cc0 = arms[0]["events"] / arms[0]["observed"] if arms[0]["observed"] else 0.0
    miss1 = cc1 if assumed_missing_risk_treated is None else assumed_missing_risk_treated
    miss0 = cc0 if assumed_missing_risk_comparator is None else assumed_missing_risk_comparator

    risk1 = (arms[1]["events"] + arms[1]["missing"] * miss1) / arms[1]["n"]
    risk0 = (arms[0]["events"] + arms[0]["missing"] * miss0) / arms[0]["n"]
    lower = (
        arms[1]["events"] / arms[1]["n"]
        - (arms[0]["events"] + arms[0]["missing"]) / arms[0]["n"]
    )
    upper = (
        (arms[1]["events"] + arms[1]["missing"]) / arms[1]["n"]
        - arms[0]["events"] / arms[0]["n"]
    )
    return MissingOutcomeResult(
        n_treated=arms[1]["n"], n_comparator=arms[0]["n"],
        observed_treated=arms[1]["observed"], observed_comparator=arms[0]["observed"],
        events_treated=arms[1]["events"], events_comparator=arms[0]["events"],
        missing_treated=arms[1]["missing"], missing_comparator=arms[0]["missing"],
        complete_case_risk_treated=100.0 * cc1,
        complete_case_risk_comparator=100.0 * cc0,
        assumed_missing_risk_treated=100.0 * miss1,
        assumed_missing_risk_comparator=100.0 * miss0,
        risk_treated=100.0 * risk1, risk_comparator=100.0 * risk0,
        risk_difference=100.0 * (risk1 - risk0),
        rd_lower_bound=100.0 * lower, rd_upper_bound=100.0 * upper,
    )
