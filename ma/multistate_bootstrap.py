"""Patient-cluster bootstrap uncertainty for estimated multi-state generators."""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np
import pandas as pd

from ma.multistate_estimation import estimate_transition_intensities


@dataclass(frozen=True)
class TransitionBootstrapResult:
    states: tuple[str, ...]
    point_generator: np.ndarray
    generator_draws: np.ndarray
    mean_generator: np.ndarray
    covariance_off_diagonal: np.ndarray
    interval_table: pd.DataFrame
    requested_draws: int
    accepted_draws: int
    seed: int
    unique_patients: int
    warnings: tuple[str, ...]


def bootstrap_transition_intensities(
    data: pd.DataFrame,
    *,
    states=None,
    simulations: int = 1000,
    seed: int = 2026,
    confidence_level: float = 0.95,
    patient_col: str = "patient_id",
    from_col: str = "from_state",
    duration_col: str = "duration_years",
    to_col: str = "to_state",
    event_col: str = "event",
) -> TransitionBootstrapResult:
    """Resample whole patients (all their spells) and refit the generator.

    Draws preserve within-patient spell clusters. The returned covariance is
    for the flattened off-diagonal intensities in row-major order. Failed
    replicates are rejected; at least 80% of requested draws must be valid.
    """
    required = [patient_col, from_col, duration_col, to_col, event_col]
    if not isinstance(data, pd.DataFrame) or any(c not in data.columns for c in required):
        raise ValueError(f"Input must contain columns: {', '.join(required)}.")
    if not isinstance(simulations, (int, np.integer)) or isinstance(simulations, bool) or not 100 <= simulations <= 5000:
        raise ValueError("Bootstrap simulations must be an integer between 100 and 5,000.")
    if not isinstance(seed, (int, np.integer)) or isinstance(seed, bool) or seed < 0:
        raise ValueError("Bootstrap seed must be a non-negative integer.")
    if not math.isfinite(confidence_level) or not 0.5 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than 0.5 and below 1.")
    if data.empty or data[patient_col].isna().any():
        raise ValueError("Bootstrap data must contain non-missing patient identifiers.")
    patient_ids = data[patient_col].astype(str).str.strip()
    if (patient_ids == "").any():
        raise ValueError("Patient identifiers cannot be blank.")
    unique_ids = patient_ids.unique()
    if len(unique_ids) < 2:
        raise ValueError("At least two unique patients are required for cluster bootstrap.")
    clean = data.copy()
    clean[patient_col] = patient_ids
    point = estimate_transition_intensities(
        clean, states=states, confidence_level=confidence_level,
        patient_col=patient_col, from_col=from_col, duration_col=duration_col,
        to_col=to_col, event_col=event_col,
    )
    rng = np.random.default_rng(int(seed))
    patient_rows = {pid: clean.loc[clean[patient_col] == pid] for pid in unique_ids}
    draws = []
    attempts = 0
    max_attempts = simulations * 5
    while len(draws) < simulations and attempts < max_attempts:
        attempts += 1
        sampled = rng.choice(unique_ids, size=len(unique_ids), replace=True)
        pieces = []
        for occurrence, pid in enumerate(sampled):
            block = patient_rows[pid].copy()
            # Each sampled copy is a distinct bootstrap cluster.
            block[patient_col] = f"boot_{occurrence}"
            pieces.append(block)
        replicate = pd.concat(pieces, ignore_index=True)
        try:
            fit = estimate_transition_intensities(
                replicate, states=point.states, confidence_level=confidence_level,
                patient_col=patient_col, from_col=from_col, duration_col=duration_col,
                to_col=to_col, event_col=event_col,
            )
        except (ValueError, TypeError):
            continue
        draws.append(fit.generator)
    minimum = int(math.ceil(0.8 * simulations))
    if len(draws) < minimum:
        raise ValueError(
            f"Only {len(draws)} valid patient-bootstrap draws were obtained; "
            f"at least {minimum} are required. Review sparse states and patient follow-up."
        )
    matrices = np.asarray(draws, dtype=float)
    n = len(point.states)
    offdiag = [(i, j) for i in range(n) for j in range(n) if i != j]
    flat = np.asarray([[matrix[i, j] for i, j in offdiag] for matrix in matrices])
    covariance = np.atleast_2d(np.cov(flat, rowvar=False, ddof=1))
    alpha = 1.0 - confidence_level
    records = []
    for i, j in offdiag:
        values = matrices[:, i, j]
        records.append({
            "from_state": point.states[i], "to_state": point.states[j],
            "bootstrap_mean": float(np.mean(values)),
            "bootstrap_lower": float(np.quantile(values, alpha / 2)),
            "bootstrap_upper": float(np.quantile(values, 1 - alpha / 2)),
            "bootstrap_sd": float(np.std(values, ddof=1)),
            "point_estimate": float(point.generator[i, j]),
        })
    warnings = (
        "Whole-patient cluster resampling preserves observed within-patient spell sequences; patients are sampled with replacement.",
        "Percentile intervals and covariance describe sampling uncertainty under the supplied patient-level sampling frame; they do not address confounding, model misspecification, informative censoring or measurement error.",
        "Sparse or rare transitions may yield many zero bootstrap estimates and boundary-heavy intervals.",
        "The covariance covers flattened off-diagonal intensities in the returned state order; diagonal entries are reconstructed in every draw.",
        "This empirical bootstrap is not a Bayesian posterior and does not establish transportability to another population.",
    )
    return TransitionBootstrapResult(
        states=point.states, point_generator=point.generator,
        generator_draws=matrices, mean_generator=np.mean(matrices, axis=0),
        covariance_off_diagonal=covariance, interval_table=pd.DataFrame(records),
        requested_draws=int(simulations), accepted_draws=len(matrices),
        seed=int(seed), unique_patients=len(unique_ids), warnings=warnings,
    )
