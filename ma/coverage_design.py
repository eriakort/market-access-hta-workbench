"""Deterministic US payer utilisation-management design and patient-flow checks.

All rates and unit costs are user-entered teaching assumptions, not market benchmarks.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class UTMDesign:
    eligible_patients: int
    pa_approval_rate: float
    appeal_rate: float
    appeal_success_rate: float
    step_completion_rate: float
    reauthorisation_rate: float
    persistence_rate: float
    pa_minutes: float
    appeal_minutes: float
    reauth_minutes: float
    cost_per_review: float
    pa_bmi_min: float
    label_bmi_min: float
    label_bmi_max: float
    comorbidity_required: bool = False
    label_requires_comorbidity: bool = False
    step_required: bool = False
    step_label_compatible: bool = True
    quantity_limit_days: int = 28
    labelled_supply_days: int = 28
    reauthorisation_months: int = 12


def _rate(name: str, value: float) -> None:
    if isinstance(value, bool) or not isfinite(float(value)) or not 0 <= float(value) <= 1:
        raise ValueError(f"{name} must be between 0 and 1")


def evaluate_utm_design(design: UTMDesign) -> dict:
    """Validate a proposed policy and estimate annual flow and admin burden.

    Appeal pathway: denied initial PA requests may be appealed; successful
    appeals join the initially approved population before step/reauthorisation.
    """
    if isinstance(design.eligible_patients, bool) or not isinstance(design.eligible_patients, int) or design.eligible_patients < 0:
        raise ValueError("eligible_patients must be a non-negative integer")
    for name in ("pa_approval_rate", "appeal_rate", "appeal_success_rate",
                 "step_completion_rate", "reauthorisation_rate", "persistence_rate"):
        _rate(name, getattr(design, name))
    for name in ("pa_minutes", "appeal_minutes", "reauth_minutes", "cost_per_review",
                 "pa_bmi_min", "label_bmi_min", "label_bmi_max"):
        value = getattr(design, name)
        if isinstance(value, bool) or not isfinite(float(value)) or float(value) < 0:
            raise ValueError(f"{name} must be a finite non-negative number")
    if design.label_bmi_max < design.label_bmi_min:
        raise ValueError("label_bmi_max must be at least label_bmi_min")
    if design.quantity_limit_days < 1 or design.labelled_supply_days < 1:
        raise ValueError("quantity and labelled supply days must be positive")
    if design.reauthorisation_months not in (0, 3, 6, 9, 12, 18, 24):
        raise ValueError("reauthorisation_months must be a supported interval")

    findings = []
    if design.pa_bmi_min > design.label_bmi_max or design.pa_bmi_min < design.label_bmi_min:
        findings.append({"severity": "High", "code": "label_population_mismatch",
                         "message": "The PA BMI threshold does not align with the stated label BMI range."})
    if design.comorbidity_required and not design.label_requires_comorbidity:
        findings.append({"severity": "High", "code": "additional_comorbidity_gate",
                         "message": "A comorbidity requirement narrows the labelled population; document the clinical and policy rationale."})
    if design.step_required and not design.step_label_compatible:
        findings.append({"severity": "Critical", "code": "step_label_conflict",
                         "message": "The proposed step requirement conflicts with the configured label-compatible pathway."})
    if design.quantity_limit_days < design.labelled_supply_days:
        findings.append({"severity": "High", "code": "quantity_limit_conflict",
                         "message": "The quantity limit is shorter than the configured labelled supply interval."})
    if design.reauthorisation_months and design.reauthorisation_months < 6:
        findings.append({"severity": "Review", "code": "frequent_reauthorisation",
                         "message": "Frequent reauthorisation may add administrative friction; justify the interval and evidence requirement."})

    n = float(design.eligible_patients)
    pa_submitted = n
    pa_approved_initial = pa_submitted * design.pa_approval_rate
    denied = pa_submitted - pa_approved_initial
    appeals = denied * design.appeal_rate
    appeal_approved = appeals * design.appeal_success_rate
    approved = min(n, pa_approved_initial + appeal_approved)
    step_completed = approved * (design.step_completion_rate if design.step_required else 1.0)
    reauthorised = step_completed * (design.reauthorisation_rate if design.reauthorisation_months else 1.0)
    persistent = reauthorised * design.persistence_rate
    reviews = pa_submitted + appeals + (step_completed if design.reauthorisation_months else 0)
    admin_minutes = (pa_submitted * design.pa_minutes + appeals * design.appeal_minutes
                     + (step_completed * design.reauth_minutes if design.reauthorisation_months else 0))
    return {
        "patients": {
            "eligible": n, "pa_submitted": pa_submitted, "initially_approved": pa_approved_initial,
            "appeals": appeals, "appeal_approved": appeal_approved, "approved_after_appeal": approved,
            "step_completed": step_completed, "reauthorised": reauthorised, "persistent": persistent,
        },
        "access_rate": 0.0 if n == 0 else persistent / n,
        "appeal_rate_of_denials": 0.0 if denied == 0 else appeals / denied,
        "review_volume": reviews,
        "admin_hours": admin_minutes / 60,
        "admin_cost": reviews * design.cost_per_review,
        "findings": findings,
        "decision": "Review required" if findings else "No structural conflict detected",
        "interpretation": "Planning arithmetic only; not a coverage recommendation, legal interpretation, or observed approval forecast.",
    }
