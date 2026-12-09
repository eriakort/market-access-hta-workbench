"""Fixed-horizon inverse-probability-of-censoring weighting (IPCW).

This educational implementation models the probability that a one-year
outcome is observed, conditional on treatment and measured baseline
covariates. It is a fixed-horizon observation-weighting approach, not a
time-varying pooled-logistic censoring model or a substitute for a protocol.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


COVARIATES = ("age", "female", "hba1c", "prior_cvd", "visits")


@dataclass(frozen=True)
class IPCWResult:
    n_treated: int
    n_comparator: int
    observed_treated: int
    observed_comparator: int
    censored_treated: int
    censored_comparator: int
    observation_rate_treated: float
    observation_rate_comparator: float
    observation_probability_min: float
    observation_probability_max: float
    ess_treated: float
    ess_comparator: float
    risk_treated: float
    risk_comparator: float
    risk_difference: float
    max_abs_smd_before: float
    max_abs_smd_after: float
    balance_before: dict[str, float]
    balance_after: dict[str, float]
    weight_cap: float
    warnings: tuple[str, ...]


def _rows(cohort: list[Patient]) -> list[tuple[Patient, int, int, bool]]:
    """Return eligible new users with observed outcome and observation flag."""
    rows = []
    for patient in cohort:
        if patient.prior_event:
            continue
        treated = patient.rx_day is not None
        index = patient.rx_day if treated else patient.alt_day
        if index is None:
            continue
        if patient.event_day is not None and patient.event_day < index:
            continue
        horizon = index + YEAR
        censor_day = min(patient.end_day, ADMIN_END)
        if patient.gap is not None:
            gap_start, gap_end = patient.gap
            if gap_end > index and gap_start <= index:
                continue
            if gap_start > index and gap_start < horizon:
                censor_day = min(censor_day, gap_start)
        if censor_day <= index:
            continue
        event_observed = (
            patient.event_day is not None
            and index <= patient.event_day <= horizon
            and patient.event_day <= censor_day
        )
        outcome_observed = event_observed or censor_day >= horizon
        outcome = int(event_observed)
        rows.append((patient, int(treated), outcome, outcome_observed))
    return rows


def _fit_logistic(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Ridge-stabilised logistic regression using Newton-Raphson."""
    beta = np.zeros(x.shape[1], dtype=float)
    penalty = np.eye(x.shape[1]) * 1e-5
    penalty[0, 0] = 0.0
    for _ in range(100):
        p = 1.0 / (1.0 + np.exp(-np.clip(x @ beta, -30.0, 30.0)))
        variance = np.clip(p * (1.0 - p), 1e-8, None)
        gradient = x.T @ (y - p) - penalty @ beta
        hessian = (x.T * variance) @ x + penalty
        step = np.linalg.solve(hessian, gradient)
        beta += step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    return beta


def _probability(x: np.ndarray, beta: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x @ beta, -30.0, 30.0)))


def _ess(weights: np.ndarray) -> float:
    return float(weights.sum() ** 2 / np.square(weights).sum())


def _smd(values: np.ndarray, treatment: np.ndarray, weights: np.ndarray | None = None) -> float:
    treated = treatment == 1
    control = ~treated
    w = np.ones(len(values)) if weights is None else weights
    mt = np.average(values[treated], weights=w[treated])
    mc = np.average(values[control], weights=w[control])
    vt = np.average((values[treated] - mt) ** 2, weights=w[treated])
    vc = np.average((values[control] - mc) ** 2, weights=w[control])
    pooled = np.sqrt((vt + vc) / 2.0)
    return float((mt - mc) / pooled) if pooled > 1e-10 else 0.0


def analyse_ipcw(
    cohort: list[Patient] | None = None,
    trim_quantile: float = 0.99,
) -> IPCWResult:
    """Estimate one-year risks among observed outcomes using stabilised IPCW.

    The denominator model estimates outcome-observation probability from
    treatment and measured baseline covariates. The numerator model includes
    treatment only. Stabilised weights are applied to patients with observed
    one-year outcomes; patients censored before an event or the horizon are
    excluded from the weighted outcome calculation.
    """
    if not 0.5 <= trim_quantile <= 1.0:
        raise ValueError("trim_quantile must be between 0.5 and 1.0")
    rows = _rows(cohort if cohort is not None else make_cohort())
    if len(rows) < 20:
        raise ValueError("At least 20 eligible new users are required.")
    treatment_all = np.asarray([t for _, t, _, _ in rows], dtype=int)
    observed_all = np.asarray([int(o) for _, _, _, o in rows], dtype=float)
    raw_all = np.asarray([
        [p.age, float(p.female), p.hba1c, float(p.prior_cvd), p.visits]
        for p, _, _, _ in rows
    ], dtype=float)
    mean = raw_all.mean(axis=0)
    sd = raw_all.std(axis=0)
    sd[sd < 1e-8] = 1.0
    scaled = (raw_all - mean) / sd
    denominator_x = np.column_stack((np.ones(len(rows)), treatment_all, scaled))
    numerator_x = np.column_stack((np.ones(len(rows)), treatment_all))
    denominator_beta = _fit_logistic(denominator_x, observed_all)
    numerator_beta = _fit_logistic(numerator_x, observed_all)
    p_observed = np.clip(_probability(denominator_x, denominator_beta), 0.01, 0.99)
    p_stabilising = np.clip(_probability(numerator_x, numerator_beta), 0.01, 0.99)

    observed = observed_all == 1
    treatment = treatment_all[observed]
    outcomes = np.asarray([y for _, _, y, is_observed in rows if is_observed], dtype=float)
    raw = raw_all[observed]
    denominator = p_observed[observed]
    numerator = p_stabilising[observed]
    weights = numerator / denominator
    cap = float(np.quantile(weights, trim_quantile))
    weights = np.minimum(weights, cap)

    treated = treatment == 1
    control = ~treated
    if treated.sum() < 5 or control.sum() < 5:
        raise ValueError("At least five observed outcomes are required in each treatment arm.")
    risk_t = float(np.average(outcomes[treated], weights=weights[treated]))
    risk_c = float(np.average(outcomes[control], weights=weights[control]))
    before = {name: _smd(raw[:, i], treatment) for i, name in enumerate(COVARIATES)}
    after = {name: _smd(raw[:, i], treatment, weights) for i, name in enumerate(COVARIATES)}
    all_treated = treatment_all == 1
    all_control = ~all_treated
    obs_t = int(observed_all[all_treated].sum())
    obs_c = int(observed_all[all_control].sum())
    prob_min = float(p_observed.min())
    prob_max = float(p_observed.max())

    warnings = [
        "This is fixed-horizon observation weighting, not a time-varying IPCW model; it does not use updated covariates or censoring histories.",
        "Validity requires conditional independent censoring, positivity, correct observation-model specification, and measured predictors sufficient to explain censoring.",
        "IPCW does not address unmeasured confounding; treatment exchangeability remains a separate assumption.",
        "The synthetic cohort is illustrative, not clinical evidence.",
    ]
    if prob_min < 0.05:
        warnings.append("Some patients have very low modelled outcome-observation probability; positivity and weight stability need review.")
    if max(abs(value) for value in after.values()) > 0.1:
        warnings.append("Measured baseline covariate imbalance remains after observation weighting (absolute SMD > 0.10).")
    if min(_ess(weights[treated]), _ess(weights[control])) < 0.2 * min(treated.sum(), control.sum()):
        warnings.append("Low effective sample size after weighting: estimates may be unstable.")

    return IPCWResult(
        n_treated=int(all_treated.sum()), n_comparator=int(all_control.sum()),
        observed_treated=obs_t, observed_comparator=obs_c,
        censored_treated=int(all_treated.sum() - obs_t),
        censored_comparator=int(all_control.sum() - obs_c),
        observation_rate_treated=100.0 * obs_t / int(all_treated.sum()),
        observation_rate_comparator=100.0 * obs_c / int(all_control.sum()),
        observation_probability_min=prob_min, observation_probability_max=prob_max,
        ess_treated=_ess(weights[treated]), ess_comparator=_ess(weights[control]),
        risk_treated=100.0 * risk_t, risk_comparator=100.0 * risk_c,
        risk_difference=100.0 * (risk_t - risk_c),
        max_abs_smd_before=max(abs(v) for v in before.values()),
        max_abs_smd_after=max(abs(v) for v in after.values()),
        balance_before=before, balance_after=after, weight_cap=cap,
        warnings=tuple(warnings),
    )
