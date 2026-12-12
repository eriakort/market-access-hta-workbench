"""Covariate-adjusted cause-specific transition-intensity regression.

Fits transition-specific exponential proportional-intensity models to one
row per at-risk spell. Numeric covariates are centred at their sample means.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class MultiStateRegressionResult:
    states: tuple[str, ...]
    covariates: tuple[str, ...]
    reference_values: dict[str, float]
    generator_at_reference: np.ndarray
    coefficients: pd.DataFrame
    log_likelihood: float
    n_spells: int
    n_patients: int
    warnings: tuple[str, ...]


def _fit_poisson_transition(x, y, exposure, patient_ids, max_iter=100):
    """Fit log intensity with exposure offset using Newton steps and line search."""
    beta = np.zeros(x.shape[1], dtype=float)
    beta[0] = math.log(max(float(y.sum() / exposure.sum()), 1e-10))
    def likelihood(candidate):
        eta = np.clip(x @ candidate, -30.0, 30.0)
        rate = np.exp(eta)
        return float(np.sum(y * (np.log(exposure) + eta) - exposure * rate))
    ll = likelihood(beta)
    converged = False
    for _ in range(max_iter):
        eta = np.clip(x @ beta, -30.0, 30.0)
        rate = np.exp(eta)
        score = x.T @ (y - exposure * rate)
        information = x.T @ ((exposure * rate)[:, None] * x)
        try:
            step = np.linalg.solve(information, score)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Covariate design is rank-deficient for at least one transition; remove collinear covariates.") from exc
        if not np.all(np.isfinite(step)):
            raise ValueError("Transition regression produced a non-finite Newton step.")
        scale = 1.0
        accepted = False
        while scale >= 1e-8:
            candidate = beta + scale * step
            candidate_ll = likelihood(candidate)
            if candidate_ll >= ll - 1e-10:
                accepted = True
                break
            scale *= 0.5
        if not accepted:
            if np.max(np.abs(score)) < 1e-6:
                converged = True
                break
            raise ValueError("Transition regression failed to find a likelihood-increasing step.")
        beta, ll = candidate, candidate_ll
        if np.max(np.abs(scale * step)) < 1e-8:
            converged = True
            break
    if not converged:
        raise ValueError("Transition regression did not converge; inspect sparse events and covariate separation.")
    eta = np.clip(x @ beta, -30.0, 30.0)
    rate = np.exp(eta)
    information = x.T @ ((exposure * rate)[:, None] * x)
    bread = np.linalg.inv(information)
    scores = (y - exposure * rate)[:, None] * x
    unique = pd.unique(patient_ids)
    cluster_scores = np.vstack([scores[patient_ids == patient].sum(axis=0) for patient in unique])
    meat = cluster_scores.T @ cluster_scores
    covariance = bread @ meat @ bread
    covariance = (covariance + covariance.T) / 2.0
    return beta, covariance, ll, len(unique)


def fit_transition_intensity_regression(
    data: pd.DataFrame,
    covariates,
    *,
    patient_col="patient_id",
    from_col="from_state",
    duration_col="duration_years",
    to_col="to_state",
    event_col="event",
    states=None,
    max_iter=100,
) -> MultiStateRegressionResult:
    """Fit cause-specific exponential transition regressions with cluster-robust SEs.

    Each origin/destination intensity has its own intercept and covariate
    effects. A spell ending in another destination contributes exposure but
    no event to the transition-specific likelihood. Covariates must be numeric.
    """
    covariates = tuple(str(c).strip() for c in covariates)
    if not covariates or any(not c for c in covariates) or len(set(covariates)) != len(covariates):
        raise ValueError("Select at least one unique numeric covariate.")
    required = [patient_col, from_col, duration_col, to_col, event_col, *covariates]
    if not isinstance(data, pd.DataFrame) or any(c not in data.columns for c in required):
        raise ValueError(f"Input must contain: {', '.join(required)}.")
    frame = data[required].copy()
    if frame.empty or frame[patient_col].isna().any() or frame[from_col].isna().any():
        raise ValueError("At-risk spells, patient identifiers and origin states are required.")
    frame[patient_col] = frame[patient_col].astype(str).str.strip()
    frame[from_col] = frame[from_col].astype(str).str.strip()
    if (frame[patient_col] == "").any() or (frame[from_col] == "").any():
        raise ValueError("Patient identifiers and origin states cannot be blank.")
    try:
        duration = pd.to_numeric(frame[duration_col], errors="raise").to_numpy(float)
        event = pd.to_numeric(frame[event_col], errors="raise").to_numpy(float)
        z = frame[list(covariates)].apply(pd.to_numeric, errors="raise").to_numpy(float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Duration, event and selected covariates must be numeric.") from exc
    if not np.all(np.isfinite(duration)) or np.any(duration <= 0):
        raise ValueError("Spell durations must be finite and positive.")
    if not np.all(np.isin(event, [0.0, 1.0])):
        raise ValueError("Event indicator must contain only 0 or 1.")
    if not np.all(np.isfinite(z)):
        raise ValueError("Covariates must be complete and finite; impute or exclude missing values before fitting.")
    frame["_event"] = event.astype(int)
    frame["_duration"] = duration
    frame["_to"] = frame[to_col].fillna("").astype(str).str.strip()
    if ((frame["_event"] == 0) & (frame["_to"] != "")).any() or ((frame["_event"] == 1) & (frame["_to"] == "")).any():
        raise ValueError("Censored spells need a blank destination; event spells need a destination.")
    inferred = set(frame[from_col]) | set(frame.loc[frame["_event"] == 1, "_to"])
    names = tuple(str(s).strip() for s in (states if states is not None else sorted(inferred)))
    if len(names) < 2 or any(not s for s in names) or len(set(names)) != len(names) or not inferred.issubset(names):
        raise ValueError("Provide at least two unique states covering every observed origin and destination.")
    means = np.mean(z, axis=0)
    centred = z - means
    design = np.column_stack([np.ones(len(frame)), centred])
    if np.linalg.matrix_rank(design) != design.shape[1]:
        raise ValueError("Covariates are collinear or have no variation; use a full-rank numeric design.")
    q = np.zeros((len(names), len(names)), dtype=float)
    records = []
    total_ll = 0.0
    patient_ids = frame[patient_col].to_numpy()
    for i, origin in enumerate(names):
        origin_mask = (frame[from_col].to_numpy() == origin)
        if not np.any(origin_mask):
            if origin in set(frame.loc[frame["_event"] == 1, "_to"]):
                records.append({"from_state": origin, "to_state": "*", "term": "absorbing", "coefficient": np.nan,
                                "hazard_ratio": np.nan, "se_cluster_robust": np.nan, "ci_lower": np.nan,
                                "ci_upper": np.nan, "p_value": np.nan, "events": 0, "person_years": 0.0})
                continue
            raise ValueError(f"State '{origin}' has no observed at-risk spells.")
        for j, destination in enumerate(names):
            if i == j:
                continue
            mask = origin_mask
            y = ((frame["_event"].to_numpy()[mask] == 1) & (frame["_to"].to_numpy()[mask] == destination)).astype(float)
            exposure = frame["_duration"].to_numpy()[mask]
            x = design[mask]
            ids = patient_ids[mask]
            count = int(y.sum())
            if count == 0:
                records.append({"from_state": origin, "to_state": destination, "term": "baseline", "coefficient": np.nan,
                                "hazard_ratio": 1.0, "se_cluster_robust": np.nan, "ci_lower": np.nan,
                                "ci_upper": np.nan, "p_value": np.nan, "events": 0,
                                "person_years": float(exposure.sum())})
                continue
            beta, covariance, ll, clusters = _fit_poisson_transition(x, y, exposure, ids, max_iter=max_iter)
            total_ll += ll
            q[i, j] = math.exp(float(np.clip(beta[0], -30, 30)))
            for k, term in enumerate(("baseline", *covariates)):
                estimate = float(beta[k])
                if k == 0:
                    se = math.sqrt(max(float(covariance[k, k]), 0.0))
                else:
                    se = math.sqrt(max(float(covariance[k, k]), 0.0))
                lo, hi = estimate - 1.959963984540054 * se, estimate + 1.959963984540054 * se
                p = math.erfc(abs(estimate / se) / math.sqrt(2)) if se > 0 else np.nan
                records.append({"from_state": origin, "to_state": destination, "term": term,
                                "coefficient": estimate, "hazard_ratio": math.exp(float(np.clip(estimate, -30, 30))),
                                "se_cluster_robust": se, "ci_lower": math.exp(float(np.clip(lo, -30, 30))),
                                "ci_upper": math.exp(float(np.clip(hi, -30, 30))), "p_value": p,
                                "events": count, "person_years": float(exposure.sum()), "clusters": clusters})
        q[i, i] = -float(q[i].sum())
    warnings = (
        "Each cause-specific transition intensity has its own exponential proportional-intensity regression; covariates are centred at their sample means.",
        "Standard errors use a patient-cluster sandwich estimator; sparse clusters or few events can make Wald inference unreliable.",
        "Numeric covariates only. Categorical variables must be encoded as indicator columns before upload; assess collinearity and functional form.",
        "The model assumes constant baseline transition intensities and time-constant multiplicative covariate effects; proportionality is not tested.",
        "A competing transition ends the current spell and contributes exposure but not an event to the other cause-specific transition.",
        "The returned generator is evaluated at mean covariates and is not a marginal population-average generator.",
        "No delayed entry, time-varying covariates, recurrent-event frailty, informative censoring adjustment, or external validation is implemented.",
    )
    return MultiStateRegressionResult(
        states=names, covariates=covariates, reference_values=dict(zip(covariates, means.tolist())),
        generator_at_reference=q, coefficients=pd.DataFrame(records), log_likelihood=float(total_ll),
        n_spells=len(frame), n_patients=int(frame[patient_col].nunique()), warnings=warnings,
    )
