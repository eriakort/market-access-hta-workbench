"""Propensity-score and doubly robust estimators for the synthetic RWE lab.

Educational implementations only. They do not replace a prespecified protocol,
validated statistical software, expert review, or sensitivity analysis.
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


@dataclass(frozen=True)
class DoublyRobustResult:
    n: int
    n_treated: int
    n_comparator: int
    risk_treated: float
    risk_comparator: float
    risk_difference: float
    standard_error: float
    ci_lower: float
    ci_upper: float
    propensity_min: float
    propensity_max: float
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


def _raw_covariates(rows: list[tuple[Patient, int, int]]) -> np.ndarray:
    return np.asarray([
        [p.age, float(p.female), p.hba1c, float(p.prior_cvd), p.visits]
        for p, _, _ in rows
    ], dtype=float)


def _design_matrix(rows: list[tuple[Patient, int, int]]) -> np.ndarray:
    raw = _raw_covariates(rows)
    mean = raw.mean(axis=0)
    sd = raw.std(axis=0)
    sd[sd < 1e-8] = 1.0
    return np.column_stack((np.ones(len(raw)), (raw - mean) / sd))


def _fit_logistic(x: np.ndarray, outcome: np.ndarray) -> np.ndarray:
    """Fit ridge-stabilised logistic regression with Newton-Raphson/IRLS."""
    beta = np.zeros(x.shape[1], dtype=float)
    penalty = np.eye(x.shape[1]) * 1e-5
    penalty[0, 0] = 0.0
    for _ in range(100):
        eta = np.clip(x @ beta, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-eta))
        variance = np.clip(p * (1.0 - p), 1e-8, None)
        gradient = x.T @ (outcome - p) - penalty @ beta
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
    """Estimate a measured-confounder-adjusted 1-year risk difference using IPTW."""
    if not 0.5 <= trim_quantile <= 1.0:
        raise ValueError("trim_quantile must be between 0.5 and 1.0")
    rows = _eligible(cohort if cohort is not None else make_cohort())
    if len(rows) < 20:
        raise ValueError("At least 20 eligible new users are required.")
    treatment = np.asarray([t for _, t, _ in rows], dtype=int)
    outcomes = np.asarray([y for _, _, y in rows], dtype=float)
    raw = _raw_covariates(rows)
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


def analyse_doubly_robust(cohort: list[Patient] | None = None) -> DoublyRobustResult:
    """Estimate the marginal 1-year risk difference with augmented IPTW (AIPW).

    The estimator combines a propensity model and separate treated/control
    outcome-regression models. Under the usual identification assumptions it is
    consistent if either nuisance model is correctly specified. This does not
    protect against unmeasured confounding, selection, or poor positivity.
    The influence-curve standard error is conditional on the fitted nuisance
    models and is an educational approximation, not a substitute for a full
    bootstrap or robust analysis plan.
    """
    rows = _eligible(cohort if cohort is not None else make_cohort())
    if len(rows) < 20:
        raise ValueError("At least 20 eligible new users are required.")
    treatment = np.asarray([t for _, t, _ in rows], dtype=int)
    outcomes = np.asarray([y for _, _, y in rows], dtype=float)
    treated = treatment == 1
    control = ~treated
    if treated.sum() < 5 or control.sum() < 5:
        raise ValueError("At least five patients are required in each treatment arm.")

    x = _design_matrix(rows)
    propensity = np.clip(_fit_logistic(x, treatment), 0.01, 0.99)
    model_treated = _fit_logistic(x[treated], outcomes[treated])
    model_control = _fit_logistic(x[control], outcomes[control])

    # Predict both potential-outcome risks for every eligible patient.
    mu1 = np.clip(model_treated @ np.zeros(1), 0.0, 1.0) if False else None
    # Recover fitted coefficients by fitting the same model in prediction form.
    def fit_coefficients(x_arm: np.ndarray, y_arm: np.ndarray) -> np.ndarray:
        beta = np.zeros(x_arm.shape[1], dtype=float)
        penalty = np.eye(x_arm.shape[1]) * 1e-5
        penalty[0, 0] = 0.0
        for _ in range(100):
            p = 1.0 / (1.0 + np.exp(-np.clip(x_arm @ beta, -30.0, 30.0)))
            variance = np.clip(p * (1.0 - p), 1e-8, None)
            step = np.linalg.solve((x_arm.T * variance) @ x_arm + penalty,
                                   x_arm.T @ (y_arm - p) - penalty @ beta)
            beta += step
            if float(np.max(np.abs(step))) < 1e-8:
                break
        return beta

    beta1 = fit_coefficients(x[treated], outcomes[treated])
    beta0 = fit_coefficients(x[control], outcomes[control])
    mu1 = 1.0 / (1.0 + np.exp(-np.clip(x @ beta1, -30.0, 30.0)))
    mu0 = 1.0 / (1.0 + np.exp(-np.clip(x @ beta0, -30.0, 30.0)))

    score1 = mu1 + treated * (outcomes - mu1) / propensity
    score0 = mu0 + control * (outcomes - mu0) / (1.0 - propensity)
    risk1 = float(score1.mean())
    risk0 = float(score0.mean())
    influence = (score1 - score0) - (risk1 - risk0)
    se = float(np.std(influence, ddof=1) / np.sqrt(len(rows)))
    warnings = [
        "Double robustness requires at least one nuisance model to be correctly specified and all causal identification assumptions to hold.",
        "Neither AIPW nor IPTW controls unmeasured confounding; frailty is deliberately unobserved.",
        "The interval uses an influence-curve approximation; a prespecified bootstrap and sensitivity analyses are advisable.",
        "Complete-follow-up restriction may select patients; assess censoring and missingness in real data.",
    ]
    if propensity.min() < 0.05 or propensity.max() > 0.95:
        warnings.append("Limited propensity-score overlap: inspect positivity and consider a different estimand.")
    return DoublyRobustResult(
        n=len(rows), n_treated=int(treated.sum()), n_comparator=int(control.sum()),
        risk_treated=100.0 * risk1, risk_comparator=100.0 * risk0,
        risk_difference=100.0 * (risk1 - risk0), standard_error=100.0 * se,
        ci_lower=100.0 * (risk1 - risk0 - 1.96 * se),
        ci_upper=100.0 * (risk1 - risk0 + 1.96 * se),
        propensity_min=float(propensity.min()), propensity_max=float(propensity.max()),
        warnings=tuple(warnings),
    )
