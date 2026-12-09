"""Propensity-score weighting lab for the deterministic RWE cohort.

This is an educational implementation of stabilized inverse-probability
of treatment weighting (IPTW), not a production causal-inference package.
It uses measured baseline covariates only; unmeasured frailty remains.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


COVARIATES = ("age", "female", "hba1c", "prior_cvd", "visits")


@dataclass(frozen=True)
class WeightingResult:
    n_treated: int
    n_comparator: int
    prevalence: float
    propensity_min: float
    propensity_max: float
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


def _eligible(cohort: list[Patient]) -> list[tuple[Patient, int, int]]:
    """New users with an active-comparator start and complete 365-day observation."""
    rows = []
    for patient in cohort:
        treated = patient.rx_day is not None
        if treated:
            index = patient.rx_day
        elif patient.alt_day is not None:
            index = patient.alt_day
        else:
            continue
        if patient.prior_event or (patient.event_day is not None and patient.event_day < index):
            continue
        stop = min(patient.end_day, ADMIN_END)
        if patient.gap and patient.gap[0] < index + YEAR:
            continue
        if stop < index + YEAR:
            continue
        outcome = int(patient.event_day is not None and index <= patient.event_day <= index + YEAR)
        rows.append((patient, int(treated), outcome))
    return rows


def _design_matrix(rows: list[tuple[Patient, int, int]]) -> np.ndarray:
    raw = np.asarray([
        [p.age, float(p.female), p.hba1c, float(p.prior_cvd), p.visits]
        for p, _, _ in rows
    ], dtype=float)
    mean = raw.mean(axis=0)
    sd = raw.std(axis=0)
    sd[sd < 1e-8] = 1.0
    return np.column_stack((np.ones(len(raw)), (raw - mean) / sd))


def _fit_logistic(x: np.ndarray, treatment: np.ndarray) -> np.ndarray:
    """Fit a ridge-stabilised logistic model with Newton-Raphson/IRLS."""
    beta = np.zeros(x.shape[1], dtype=float)
    penalty = np.eye(x.shape[1]) * 1e-5
    penalty[0, 0] = 0.0
    for _ in range(100):
        eta = np.clip(x @ beta, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-eta))
        variance = np.clip(p * (1.0 - p), 1e-8, None)
        gradient = x.T @ (treatment - p) - penalty @ beta
        hessian = (x.T * variance) @ x + penalty
        step = np.linalg.solve(hessian, gradient)
        beta += step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    eta = np.clip(x @ beta, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-eta))


def _smd(values: np.ndarray, treatment: np.ndarray, weights: np.ndarray | None = None) -> float:
    treated = treatment == 1
    control = ~treated
    wt = np.ones(len(values)) if weights is None else weights
    mt = np.average(values[treated], weights=wt[treated])
    mc = np.average(values[control], weights=wt[control])
    vt = np.average((values[treated] - mt) ** 2, weights=wt[treated])
    vc = np.average((values[control] - mc) ** 2, weights=wt[control])
    pooled = np.sqrt((vt + vc) / 2.0)
    return float((mt - mc) / pooled) if pooled > 1e-10 else 0.0


def _ess(weights: np.ndarray) -> float:
    return float(weights.sum() ** 2 / np.square(weights).sum())


def analyse_iptw(cohort: list[Patient] | None = None, trim_quantile: float = 0.99) -> WeightingResult:
    """Estimate a measured-confounder-adjusted 1-year risk difference.

    Stabilized weights are truncated at the requested upper quantile. Patients
    without a full year of observable follow-up are excluded rather than treated
    as event-free. This complete-case restriction is itself a limitation.
    """
    if not 0.5 <= trim_quantile <= 1.0:
        raise ValueError("trim_quantile must be between 0.5 and 1.0")
    rows = _eligible(cohort if cohort is not None else make_cohort())
    if len(rows) < 20:
        raise ValueError("At least 20 eligible new users are required.")
    treatment = np.asarray([t for _, t, _ in rows], dtype=int)
    outcomes = np.asarray([y for _, _, y in rows], dtype=float)
    raw = np.asarray([
        [p.age, float(p.female), p.hba1c, float(p.prior_cvd), p.visits]
        for p, _, _ in rows
    ], dtype=float)
    x = _design_matrix(rows)
    propensity = np.clip(_fit_logistic(x, treatment), 0.01, 0.99)
    prevalence = float(treatment.mean())
    weights = np.where(treatment == 1, prevalence / propensity,
                       (1.0 - prevalence) / (1.0 - propensity))
    cap = float(np.quantile(weights, trim_quantile))
    weights = np.minimum(weights, cap)

    before = {name: _smd(raw[:, i], treatment) for i, name in enumerate(COVARIATES)}
    after = {name: _smd(raw[:, i], treatment, weights) for i, name in enumerate(COVARIATES)}
    treated = treatment == 1
    control = ~treated
    risk_t = float(np.average(outcomes[treated], weights=weights[treated]))
    risk_c = float(np.average(outcomes[control], weights=weights[control]))
    warnings = []
    if propensity.min() < 0.05 or propensity.max() > 0.95:
        warnings.append("Limited propensity-score overlap: inspect positivity and consider a different estimand.")
    if max(abs(value) for value in after.values()) > 0.1:
        warnings.append("Residual measured-covariate imbalance remains (absolute SMD > 0.10).")
    if min(_ess(weights[treated]), _ess(weights[control])) < 0.2 * min(treated.sum(), control.sum()):
        warnings.append("Low effective sample size: weighted estimates may be unstable.")
    warnings.append("IPTW cannot remove unmeasured confounding; frailty is deliberately unobserved in this cohort.")
    warnings.append("Complete-follow-up restriction may select patients; assess censoring and missingness in real data.")

    return WeightingResult(
        n_treated=int(treated.sum()), n_comparator=int(control.sum()),
        prevalence=prevalence, propensity_min=float(propensity.min()),
        propensity_max=float(propensity.max()),
        ess_treated=_ess(weights[treated]), ess_comparator=_ess(weights[control]),
        risk_treated=100.0 * risk_t, risk_comparator=100.0 * risk_c,
        risk_difference=100.0 * (risk_t - risk_c),
        max_abs_smd_before=max(abs(v) for v in before.values()),
        max_abs_smd_after=max(abs(v) for v in after.values()),
        balance_before=before, balance_after=after, weight_cap=cap,
        warnings=tuple(warnings),
    )
