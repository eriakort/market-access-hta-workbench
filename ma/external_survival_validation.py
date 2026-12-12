"""Independent external validation for parametric survival predictions.

Validation data are not used to fit or tune the model. Calibration is compared
with an external Kaplan-Meier estimate; prediction error uses IPCW Brier scores.
This is a compact educational implementation, not a substitute for specialist
survival-analysis software or a prespecified statistical analysis plan.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class ExternalValidationResult:
    calibration: tuple[dict, ...]
    brier_scores: tuple[dict, ...]
    integrated_brier_score: float
    n: int
    events: int
    censoring: int
    warnings: tuple[str, ...]


def _validate_data(times: Sequence[float], events: Sequence[int]):
    t = np.asarray(times, dtype=float)
    raw = np.asarray(events)
    if t.ndim != 1 or raw.ndim != 1 or len(t) != len(raw) or len(t) < 10:
        raise ValueError("provide at least 10 paired external follow-up times and event indicators")
    if not np.isfinite(t).all() or (t <= 0).any():
        raise ValueError("external follow-up times must be finite and positive")
    if not np.isin(raw, [0, 1, False, True]).all():
        raise ValueError("event indicators must contain only 1 (event) or 0 (censored)")
    e = raw.astype(int)
    if e.sum() < 2 or (1 - e).sum() < 1:
        raise ValueError("external validation requires at least two events and one censored observation")
    return t, e


def _km_at(times: np.ndarray, events: np.ndarray, query: float):
    """KM survival and Greenwood standard error at query time."""
    risk = len(times)
    survival = 1.0
    greenwood = 0.0
    for point in np.unique(times[times <= query]):
        at_risk = int(np.sum(times >= point))
        deaths = int(np.sum((times == point) & (events == 1)))
        if deaths:
            if at_risk <= deaths:
                survival = 0.0
            else:
                survival *= 1.0 - deaths / at_risk
                greenwood += deaths / (at_risk * (at_risk - deaths))
    se = survival * np.sqrt(greenwood) if survival > 0 else 0.0
    remaining = int(np.sum(times >= query))
    return float(survival), float(se), remaining


def _censor_survival_before(times: np.ndarray, events: np.ndarray, query: float):
    """Reverse-KM estimate G(query-) for IPCW weights."""
    survival = 1.0
    for point in np.unique(times[times < query]):
        at_risk = int(np.sum(times >= point))
        censored = int(np.sum((times == point) & (events == 0)))
        if censored and at_risk > censored:
            survival *= 1.0 - censored / at_risk
        elif censored:
            return 0.0
    return float(survival)


def _predict_survival(family: str, parameters: dict, times: np.ndarray):
    if family == "exponential":
        rate = float(parameters["rate"])
        if not np.isfinite(rate) or rate <= 0:
            raise ValueError("exponential rate must be finite and positive")
        prediction = np.exp(-rate * times)
    elif family == "weibull":
        scale, shape = float(parameters["scale"]), float(parameters["shape"])
        if not np.isfinite([scale, shape]).all() or scale <= 0 or shape <= 0:
            raise ValueError("Weibull scale and shape must be finite and positive")
        prediction = np.exp(-np.power(times / scale, shape))
    else:
        raise ValueError("external validation supports exponential and Weibull models")
    return np.asarray(prediction, dtype=float)


def validate_external_survival(
    times: Sequence[float],
    events: Sequence[int],
    *,
    family: str,
    parameters: dict,
    evaluation_times: Sequence[float],
    censoring_floor: float = 0.05,
) -> ExternalValidationResult:
    """Compare a locked parametric model with independent right-censored IPD.

    The calibration table reports external KM survival and Greenwood SE.
    IPCW Brier scores use reverse-KM censoring weights. Scores are omitted at
    horizons where censoring support falls below censoring_floor.
    """
    t, e = _validate_data(times, events)
    horizons = np.asarray(evaluation_times, dtype=float)
    if horizons.ndim != 1 or len(horizons) < 2 or not np.isfinite(horizons).all():
        raise ValueError("provide at least two finite evaluation times")
    if (horizons <= 0).any() or np.any(np.diff(horizons) <= 0):
        raise ValueError("evaluation times must be positive, unique and strictly increasing")
    if horizons[-1] > float(np.max(t)):
        raise ValueError("evaluation times cannot exceed the maximum external follow-up")
    if not np.isfinite(censoring_floor) or not 0 < censoring_floor <= 1:
        raise ValueError("censoring support floor must be in (0, 1]")
    predictions = _predict_survival(family, parameters, horizons)
    calibration, brier, warnings = [], [], []
    for horizon, predicted in zip(horizons, predictions):
        observed, se, risk = _km_at(t, e, float(horizon))
        calibration.append({
            "time": float(horizon), "predicted_survival": float(predicted),
            "external_km_survival": observed, "greenwood_se": se,
            "at_risk": risk, "calibration_error": float(predicted - observed),
        })
        g_horizon = _censor_survival_before(t, e, float(horizon))
        if g_horizon < censoring_floor:
            warnings.append(
                f"IPCW Brier score at {horizon:g} omitted: censoring survival "
                f"{g_horizon:.3f} is below the support floor {censoring_floor:.3f}."
            )
            continue
        case = (e == 1) & (t <= horizon)
        control = t >= horizon
        score_sum = 0.0
        if np.any(case):
            weights = np.array([
                1.0 / max(_censor_survival_before(t, e, float(value)), censoring_floor)
                for value in t[case]
            ])
            score_sum += float(np.sum(weights * (predicted ** 2)))
        if np.any(control):
            score_sum += float(np.sum((1.0 / g_horizon) * ((1.0 - predicted) ** 2) * control.sum() / control.sum()))
        score = score_sum / len(t)
        brier.append({"time": float(horizon), "ipcw_brier_score": score,
                      "censoring_survival": g_horizon, "n_cases": int(case.sum()),
                      "n_controls": int(control.sum())})
    if len(brier) >= 2:
        x = np.asarray([row["time"] for row in brier])
        y = np.asarray([row["ipcw_brier_score"] for row in brier])
        ibs = float(np.trapz(y, x) / (x[-1] - x[0]))
    else:
        ibs = float("nan")
        warnings.append("Integrated Brier score unavailable: fewer than two supported horizons.")
    if np.any(t < horizons[0]):
        warnings.append("Early follow-up is not represented in the requested evaluation window.")
    warnings.append(
        "External calibration and IPCW prediction error do not establish transportability, "
        "causal validity, or long-term extrapolation plausibility."
    )
    return ExternalValidationResult(
        tuple(calibration), tuple(brier), ibs, len(t), int(e.sum()),
        int((1 - e).sum()), tuple(warnings),
    )
