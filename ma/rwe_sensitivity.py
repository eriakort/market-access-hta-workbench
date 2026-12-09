"""E-value sensitivity analysis for risk-ratio estimates.

The E-value quantifies the minimum strength of association an unmeasured
confounder would need with both treatment and outcome, conditional on measured
covariates, to explain away a point estimate under the standard assumptions.
It does not establish that such a confounder exists or remove bias.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EValueResult:
    risk_ratio: float
    e_value: float
    direction: str


def calculate_e_value(risk_treated: float, risk_comparator: float) -> EValueResult:
    """Calculate the E-value from marginal risks expressed as percentages."""
    for name, value in (("risk_treated", risk_treated), ("risk_comparator", risk_comparator)):
        if not math.isfinite(value) or not 0.0 < value <= 100.0:
            raise ValueError(f"{name} must be greater than 0 and at most 100.")
    rr = risk_treated / risk_comparator
    if math.isclose(rr, 1.0, rel_tol=1e-12, abs_tol=1e-12):
        return EValueResult(risk_ratio=rr, e_value=1.0, direction="null")
    rr_from_null = rr if rr > 1.0 else 1.0 / rr
    e_value = rr_from_null + math.sqrt(rr_from_null * (rr_from_null - 1.0))
    direction = "higher risk with treatment" if rr > 1.0 else "lower risk with treatment"
    return EValueResult(risk_ratio=rr, e_value=e_value, direction=direction)
