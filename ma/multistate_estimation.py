"""Estimate constant cause-specific transition intensities from multi-state histories.

Input is one row per at-risk spell: patient_id, from_state, duration_years,
to_state (blank for censoring), event (0/1). A spell ends at the first
observed transition out of its origin state or censoring.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TransitionEstimate:
    states: tuple[str, ...]
    generator: np.ndarray
    table: pd.DataFrame
    log_likelihood: float
    n_spells: int
    n_events: int
    total_person_years: float
    warnings: tuple[str, ...]


def estimate_transition_intensities(
    data: pd.DataFrame,
    *,
    patient_col: str = "patient_id",
    from_col: str = "from_state",
    duration_col: str = "duration_years",
    to_col: str = "to_state",
    event_col: str = "event",
    states=None,
    confidence_level: float = 0.95,
) -> TransitionEstimate:
    """Fit exponential cause-specific transition intensities by origin state.

    For each origin state, the MLE for each destination intensity is
    events(origin->destination) / total time at risk in that origin state.
    The diagonal is minus the sum of outgoing intensities. Wald intervals
    are reported on the log-rate scale; zero-event upper bounds use the
    exact Poisson 95%-style bound generalised to the requested confidence.
    """
    required = [patient_col, from_col, duration_col, to_col, event_col]
    if not isinstance(data, pd.DataFrame) or any(c not in data.columns for c in required):
        raise ValueError(f"Input must be a DataFrame containing columns: {', '.join(required)}.")
    frame = data[required].copy()
    if frame.empty:
        raise ValueError("At least one at-risk spell is required.")
    if frame[patient_col].isna().any() or frame[from_col].isna().any():
        raise ValueError("Patient identifiers and origin states cannot be missing.")
    frame[patient_col] = frame[patient_col].astype(str).str.strip()
    frame[from_col] = frame[from_col].astype(str).str.strip()
    if (frame[patient_col] == "").any() or (frame[from_col] == "").any():
        raise ValueError("Patient identifiers and origin states cannot be blank.")
    try:
        duration = pd.to_numeric(frame[duration_col], errors="raise").to_numpy(dtype=float)
        event = pd.to_numeric(frame[event_col], errors="raise").to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Duration and event columns must be numeric.") from exc
    if not np.all(np.isfinite(duration)) or np.any(duration <= 0):
        raise ValueError("Every at-risk spell duration must be finite and positive.")
    if not np.all(np.isin(event, [0.0, 1.0])):
        raise ValueError("Event indicator must contain only 0 (censored) or 1 (transition).")
    frame["_duration"] = duration
    frame["_event"] = event.astype(int)
    frame["_to"] = frame[to_col].fillna("").astype(str).str.strip()
    if ((frame["_event"] == 0) & (frame["_to"] != "")).any():
        raise ValueError("Censored spells must have a blank destination state.")
    if ((frame["_event"] == 1) & (frame["_to"] == "")).any():
        raise ValueError("Transition events must specify a destination state.")
    inferred = set(frame[from_col]) | set(frame.loc[frame["_event"] == 1, "_to"])
    names = tuple(str(s).strip() for s in (states if states is not None else sorted(inferred)))
    if len(names) < 2 or any(not s for s in names) or len(set(names)) != len(names):
        raise ValueError("Provide at least two unique, non-empty states.")
    if not inferred.issubset(set(names)):
        raise ValueError("Observed origin/destination states must be included in the state list.")
    if not math.isfinite(confidence_level) or not 0.5 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than 0.5 and below 1.")
    z = 1.959963984540054 if abs(confidence_level - 0.95) < 1e-12 else _normal_quantile((1 + confidence_level) / 2)
    n = len(names)
    index = {name: i for i, name in enumerate(names)}
    q = np.zeros((n, n), dtype=float)
    records = []
    ll = 0.0
    for origin in names:
        subset = frame[frame[from_col] == origin]
        exposure = float(subset["_duration"].sum())
        terminal_without_followup = exposure <= 0 and origin in set(frame.loc[frame["_event"] == 1, "_to"])
        if exposure <= 0 and not terminal_without_followup:
            raise ValueError(f"State '{origin}' has no observed person-time and is not an observed terminal state.")
        for destination in names:
            if destination == origin:
                continue
            count = int(((subset["_event"] == 1) & (subset["_to"] == destination)).sum())
            rate = count / exposure if exposure > 0 else 0.0
            q[index[origin], index[destination]] = rate
            alpha = 1.0 - confidence_level
            if exposure <= 0:
                lower, upper = 0.0, np.nan
                se_log = np.nan
            elif count:
                se_log = 1.0 / math.sqrt(count)
                lower = math.exp(math.log(rate) - z * se_log)
                upper = math.exp(math.log(rate) + z * se_log)
                ll += count * math.log(rate) - rate * exposure
            else:
                se_log = np.nan
                lower = 0.0
                upper = -math.log(alpha / 2.0) / exposure
                ll -= rate * exposure
            records.append({
                "from_state": origin, "to_state": destination,
                "events": count, "person_years": exposure,
                "intensity_per_year": rate, "se_log_intensity": se_log,
                "ci_lower": lower, "ci_upper": upper,
                "confidence_level": confidence_level,
            })
        q[index[origin], index[origin]] = -float(q[index[origin]].sum())
    warnings = (
        "Constant cause-specific transition intensities are assumed within each origin state and over follow-up.",
        "The exponential likelihood assumes independent, non-informative censoring conditional on the supplied risk spells.",
        "Intervals are transition-specific Poisson/log-rate intervals; they do not account for within-patient clustering or covariates.",
        "This estimator does not model delayed entry, time-varying effects, recurrent-event dependence, or uncertainty in state classification.",
        "Use one row per at-risk spell ending at the first transition out of its origin state or censoring; do not create one row per possible destination.",
        "A destination-only state with no observed person-time is treated as absorbing for this fitted generator; its outgoing intensities are fixed at zero and no confidence intervals are estimated. Confirm this clinical assumption before use.",
    )
    table = pd.DataFrame(records)
    return TransitionEstimate(
        states=names, generator=q, table=table, log_likelihood=float(ll),
        n_spells=len(frame), n_events=int(frame["_event"].sum()),
        total_person_years=float(frame["_duration"].sum()), warnings=warnings,
    )


def _normal_quantile(p: float) -> float:
    """Acklam inverse-normal approximation; avoids a SciPy dependency."""
    a = (-39.6968302866538, 220.946098424521, -275.928510446969,
         138.357751867269, -30.6647980661472, 2.50662827745924)
    b = (-54.4760987982241, 161.585836858041, -155.698979859887,
         66.8013118877197, -13.2806815528857)
    c = (-0.00778489400243029, -0.322396458041136, -2.40075827716184,
         -2.54973253934373, 4.37466414146497, 2.93816398269878)
    d = (0.00778469570904146, 0.32246712907004, 2.445134137143, 3.75440866190742)
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 0.97575:
        return -_normal_quantile(1-p)
    q = p - 0.5
    r = q*q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
