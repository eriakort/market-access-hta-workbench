"""Survival estimands and extrapolation diagnostics for parametric curves."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ma.partitioned_survival import SurvivalCurve


@dataclass(frozen=True)
class CurveEstimands:
    median_survival: float | None
    rmst_observed_window: float
    rmst_full_horizon: float
    extrapolated_rmst: float
    extrapolated_rmst_share: float
    landmark_survival: tuple[dict, ...]


@dataclass(frozen=True)
class ComparativeEstimands:
    treatment: CurveEstimands
    comparator: CurveEstimands
    incremental_rmst_observed_window: float
    incremental_rmst_full_horizon: float
    horizon_years: float
    observed_followup_years: float
    warnings: tuple[str, ...]


def _median_survival(curve: SurvivalCurve, upper: float) -> float | None:
    if float(curve.survival(np.asarray([upper]))[0]) > 0.5:
        return None
    low, high = 0.0, upper
    for _ in range(80):
        mid = (low + high) / 2.0
        if float(curve.survival(np.asarray([mid]))[0]) > 0.5:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def _curve_estimands(curve: SurvivalCurve, observed: float, horizon: float,
                     landmarks: np.ndarray, step: float) -> CurveEstimands:
    grid = np.arange(0.0, horizon, step)
    if len(grid) == 0 or grid[-1] < horizon:
        grid = np.append(grid, horizon)
    elif grid[-1] != horizon:
        grid = np.append(grid, horizon)
    survival = np.asarray(curve.survival(grid), dtype=float)
    if not np.isfinite(survival).all() or (survival < 0).any() or (survival > 1).any():
        raise ValueError("survival curve returned invalid probabilities")
    if np.any(np.diff(survival) > 1e-8):
        raise ValueError("survival curve must be non-increasing")
    observed_grid = grid[grid <= observed]
    if observed_grid[-1] < observed:
        observed_grid = np.append(observed_grid, observed)
    observed_survival = np.asarray(curve.survival(observed_grid), dtype=float)
    rmst_observed = float(np.trapz(observed_survival, observed_grid))
    rmst_total = float(np.trapz(survival, grid))
    extrapolated = max(0.0, rmst_total - rmst_observed)
    rows = []
    for point in landmarks:
        rows.append({"time": float(point), "survival": float(curve.survival(np.asarray([point]))[0])})
    return CurveEstimands(
        _median_survival(curve, horizon), rmst_observed, rmst_total,
        extrapolated, extrapolated / rmst_total if rmst_total > 0 else 0.0,
        tuple(rows),
    )


def compare_survival_estimands(
    treatment_family: str,
    treatment_parameters: dict,
    comparator_family: str,
    comparator_parameters: dict,
    *,
    observed_followup_years: float,
    horizon_years: float,
    landmark_times: Sequence[float] = (1.0, 2.0, 3.0, 5.0),
    integration_step_years: float = 1.0 / 120.0,
) -> ComparativeEstimands:
    """Calculate median, landmark survival and RMST for two locked curves.

    RMST is the area under the survival curve from zero to the specified
    truncation time. The observed-window RMST is only a numerical benchmark
    over the stated follow-up window; it is not a nonparametric estimate.
    """
    values = np.asarray([observed_followup_years, horizon_years, integration_step_years], dtype=float)
    if not np.isfinite(values).all() or observed_followup_years <= 0 or horizon_years <= 0:
        raise ValueError("observed follow-up and horizon must be finite and positive")
    if observed_followup_years > horizon_years:
        raise ValueError("observed follow-up cannot exceed the extrapolation horizon")
    if integration_step_years <= 0 or integration_step_years > 0.25:
        raise ValueError("integration step must be positive and no greater than 0.25 years")
    landmarks = np.asarray(landmark_times, dtype=float)
    if landmarks.ndim != 1 or not np.isfinite(landmarks).all() or (landmarks <= 0).any():
        raise ValueError("landmark times must be finite and positive")
    if len(landmarks) and np.any(landmarks > horizon_years):
        raise ValueError("landmark times cannot exceed the analysis horizon")
    if len(np.unique(landmarks)) != len(landmarks):
        raise ValueError("landmark times must be unique")
    treatment = SurvivalCurve(treatment_family, treatment_parameters)
    comparator = SurvivalCurve(comparator_family, comparator_parameters)
    t = _curve_estimands(treatment, observed_followup_years, horizon_years, landmarks, integration_step_years)
    c = _curve_estimands(comparator, observed_followup_years, horizon_years, landmarks, integration_step_years)
    warnings = (
        "RMST is a truncated mean survival estimand and depends on the chosen time horizon.",
        "The observed-window RMST here is calculated from the entered parametric curves, not from an external Kaplan–Meier estimator.",
        "Extrapolated RMST beyond observed follow-up is model-dependent and should be stress-tested across plausible curve families.",
        "Median survival is reported as not reached when the fitted curve remains above 0.5 at the analysis horizon.",
    )
    return ComparativeEstimands(
        t, c, t.rmst_observed_window - c.rmst_observed_window,
        t.rmst_full_horizon - c.rmst_full_horizon, float(horizon_years),
        float(observed_followup_years), warnings,
    )
