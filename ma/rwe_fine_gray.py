"""Covariate-adjusted Fine–Gray subdistribution-hazard regression.

The implementation uses a Breslow partial likelihood and inverse censoring
weights for subjects who experience a competing event. It is an educational
model for the synthetic cohort, not a validated clinical analysis package.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import erfc, exp, log, sqrt
import random

import numpy as np

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


_COVARIATES = ("Treatment", "Age per 10 years", "Female", "HbA1c", "Prior CVD", "Visits per 5")


@dataclass(frozen=True)
class FineGrayCoefficient:
    covariate: str
    subdistribution_hazard_ratio: float
    ci_lower: float
    ci_upper: float
    standard_error: float
    p_value: float


@dataclass(frozen=True)
class FineGrayResult:
    n: int
    mace_events: int
    competing_deaths: int
    censored: int
    coefficients: tuple[FineGrayCoefficient, ...]
    treatment_sahr: float
    treatment_ci_lower: float
    treatment_ci_upper: float
    treatment_p_value: float
    converged: bool
    iterations: int
    events_per_parameter: float
    information_condition_number: float
    treatment_mace_events: int
    comparator_mace_events: int
    warnings: tuple[str, ...]

@dataclass(frozen=True)
class FineGrayStandardizedResult:
    n: int
    horizon_days: int
    treated_risk: float
    comparator_risk: float
    risk_difference: float
    baseline_cumulative_subdistribution_hazard: float



@dataclass(frozen=True)
class FineGrayStandardizedBootstrapResult:
    treated_ci_lower: float
    treated_ci_upper: float
    comparator_ci_lower: float
    comparator_ci_upper: float
    risk_difference_ci_lower: float
    risk_difference_ci_upper: float
    treated_standard_error: float
    comparator_standard_error: float
    risk_difference_standard_error: float
    requested_replicates: int
    successful_replicates: int
    failed_replicates: int


def _rows(cohort: list[Patient]) -> list[tuple[float, int, np.ndarray]]:
    """Return duration, status (0=censor, 1=MACE, 2=competing death), covariates."""
    rows = []
    for p in cohort:
        if p.prior_event:
            continue
        if p.rx_day is not None:
            index, treatment = p.rx_day, 1
        elif p.alt_day is not None:
            index, treatment = p.alt_day, 0
        else:
            continue
        if index < p.dx_day or index >= ADMIN_END:
            continue
        if p.event_day is not None and p.event_day < index:
            continue
        if p.competing_event_day is not None and p.competing_event_day <= index:
            continue
        stop = min(float(ADMIN_END), float(p.end_day), index + YEAR)
        if p.gap:
            gap_start, gap_end = p.gap
            if gap_start <= index < gap_end:
                continue
            if gap_start > index:
                stop = min(stop, float(gap_start))
        if stop <= index:
            continue
        mace = p.event_day
        death = p.competing_event_day
        if death is not None and index < death <= stop and (mace is None or death <= mace):
            end, status = float(death), 2
        elif mace is not None and index < mace <= stop:
            end, status = float(mace), 1
        else:
            end, status = stop, 0
        x = np.asarray([
            float(treatment), (p.age - 60.0) / 10.0, float(p.female),
            p.hba1c - 8.0, float(p.prior_cvd), p.visits / 5.0,
        ], dtype=float)
        rows.append((end - index, status, x))
    return rows


def _censor_survival(times: np.ndarray, status: np.ndarray) -> dict[float, float]:
    """Kaplan–Meier estimate of remaining uncensored probability."""
    survival = 1.0
    result = {}
    for time in sorted(set(times[status == 0])):
        at_risk = int(np.sum(times >= time))
        censored = int(np.sum((times == time) & (status == 0)))
        if at_risk:
            survival *= 1.0 - censored / at_risk
        result[float(time)] = max(survival, 1e-6)
    return result


def _g_at(time: float, censor_times: list[float], censor_g: dict[float, float]) -> float:
    eligible = [t for t in censor_times if t <= time]
    return censor_g[eligible[-1]] if eligible else 1.0


def _likelihood(beta: np.ndarray, times: np.ndarray, status: np.ndarray,
                x: np.ndarray, censor_times: list[float],
                censor_g: dict[float, float]) -> tuple[float, np.ndarray, np.ndarray]:
    eta = np.clip(x @ beta, -35.0, 35.0)
    risk_score = np.exp(eta)
    loglik = 0.0
    gradient = np.zeros(x.shape[1])
    information = np.zeros((x.shape[1], x.shape[1]))
    for time in np.unique(times[status == 1]):
        events = (times == time) & (status == 1)
        # Subjects with a competing event remain in the subdistribution risk
        # set, weighted by G(t)/G(T_competing); censored subjects do not.
        competing_before = (status == 2) & (times < time)
        ordinary_at_risk = times >= time
        risk_mask = ordinary_at_risk | competing_before
        weights = np.ones(len(times), dtype=float)
        g_time = _g_at(float(time), censor_times, censor_g)
        for i in np.flatnonzero(competing_before):
            weights[i] = min(1.0, g_time / _g_at(float(times[i]), censor_times, censor_g))
        weighted_risk = weights[risk_mask] * risk_score[risk_mask]
        xr = x[risk_mask]
        s0 = float(weighted_risk.sum())
        if s0 <= 0 or not np.isfinite(s0):
            raise ValueError("Fine–Gray risk set is numerically unstable.")
        mean = (weighted_risk[:, None] * xr).sum(axis=0) / s0
        second = np.einsum("i,ij,ik->jk", weighted_risk, xr, xr) / s0
        d = int(events.sum())
        loglik += float(eta[events].sum()) - d * log(s0)
        gradient += x[events].sum(axis=0) - d * mean
        information += d * (second - np.outer(mean, mean))
    return loglik, gradient, information


def analyse_fine_gray(cohort: list[Patient] | None = None,
                      max_iterations: int = 100) -> FineGrayResult:
    """Fit adjusted Fine–Gray regression for one-year MACE cumulative incidence."""
    rows = _rows(cohort if cohort is not None else make_cohort())
    if len(rows) < 60:
        raise ValueError("At least 60 eligible patients are required for Fine–Gray modelling.")
    times = np.asarray([row[0] for row in rows], dtype=float)
    status = np.asarray([row[1] for row in rows], dtype=int)
    x = np.vstack([row[2] for row in rows])
    mace = int(np.sum(status == 1))
    deaths = int(np.sum(status == 2))
    censored = int(np.sum(status == 0))
    if mace < 20:
        raise ValueError("At least 20 MACE events are required for this adjusted Fine–Gray model.")
    if len(np.unique(x[:, 0])) < 2:
        raise ValueError("Both treatment strategies must be represented.")
    censor_g = _censor_survival(times, status)
    censor_times = sorted(censor_g)
    beta = np.zeros(x.shape[1])
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        old_ll, gradient, information = _likelihood(
            beta, times, status, x, censor_times, censor_g
        )
        try:
            step = np.linalg.solve(information, gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Fine–Gray information matrix is singular; simplify covariates or inspect overlap.") from exc
        if not np.all(np.isfinite(step)):
            raise ValueError("Fine–Gray model produced a non-finite Newton step.")
        scale = 1.0
        while scale > 1e-7:
            candidate = beta + scale * step
            candidate_ll = _likelihood(
                candidate, times, status, x, censor_times, censor_g
            )[0]
            if candidate_ll >= old_ll - 1e-10:
                break
            scale *= 0.5
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Fine–Gray model did not converge; inspect sparse patterns and model specification.")
    _, _, information = _likelihood(beta, times, status, x, censor_times, censor_g)
    try:
        information_condition_number = float(np.linalg.cond(information))
        covariance = np.linalg.inv(information)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Fine–Gray model variance could not be estimated.") from exc
    se = np.sqrt(np.maximum(np.diag(covariance), 0.0))
    if not np.all(np.isfinite(se)) or np.any(se <= 0):
        raise ValueError("Fine–Gray model produced invalid standard errors.")
    coefficients = []
    for i, name in enumerate(_COVARIATES):
        z = beta[i] / se[i]
        coefficients.append(FineGrayCoefficient(
            name, exp(float(np.clip(beta[i], -35, 35))),
            exp(float(np.clip(beta[i] - 1.96 * se[i], -35, 35))),
            exp(float(np.clip(beta[i] + 1.96 * se[i], -35, 35))),
            float(se[i]), float(erfc(abs(z) / sqrt(2.0))),
        ))
    treatment = coefficients[0]
    events_per_parameter = mace / x.shape[1]
    treatment_mace_events = int(np.sum((status == 1) & (x[:, 0] == 1)))
    comparator_mace_events = int(np.sum((status == 1) & (x[:, 0] == 0)))
    warnings = [
        "The subdistribution hazard ratio describes the relative rate of accumulation of the event-of-interest CIF; it is not a risk ratio or a cause-specific hazard ratio.",
        "The model uses a Breslow partial likelihood with estimated censoring weights for competing-event subjects; ties, censoring-model uncertainty, and small-sample inference are simplified.",
        "Causal interpretation still requires exchangeability, positivity, correct model specification, and appropriate handling of informative censoring.",
        "Fine–Gray regression does not replace reporting absolute cumulative incidence; interpret alongside the Aalen–Johansen curves.",
        "The synthetic cohort is illustrative, not clinical evidence; independent statistical validation is required before adapting this implementation to real data.",
    ]
    if events_per_parameter < 10:
        warnings.append(
            f"Only {events_per_parameter:.1f} MACE events per fitted coefficient are available; estimates may be unstable. This is a screening heuristic, not a universal sample-size rule."
        )
    if not np.isfinite(information_condition_number) or information_condition_number > 1e8:
        warnings.append(
            "The observed information matrix is poorly conditioned; inspect collinearity, sparse covariate patterns, and model stability."
        )
    return FineGrayResult(
        len(rows), mace, deaths, censored, tuple(coefficients),
        treatment.subdistribution_hazard_ratio, treatment.ci_lower,
        treatment.ci_upper, treatment.p_value, converged, iterations,
        float(events_per_parameter), information_condition_number,
        treatment_mace_events, comparator_mace_events, tuple(warnings),
    )



@dataclass(frozen=True)
class FineGrayBootstrapResult:
    estimate: float
    standard_error_log_sahr: float
    ci_lower: float
    ci_upper: float
    requested_replicates: int
    successful_replicates: int
    failed_replicates: int


def bootstrap_fine_gray(
    cohort: list[Patient],
    n_bootstrap: int = 100,
    seed: int = 20261213,
) -> FineGrayBootstrapResult:
    """Patient-level percentile bootstrap for the adjusted treatment sHR.

    Resamples patients (not person-period rows), refits the full model including
    its censoring-survival weights, and forms percentile limits on the log-sHR
    scale. The standard error is the sample SD of bootstrap log-sHR estimates.
    """
    if n_bootstrap < 20:
        raise ValueError("n_bootstrap must be at least 20.")
    if len(cohort) < 60:
        raise ValueError("At least 60 patients are required for Fine–Gray bootstrap inference.")
    estimate = analyse_fine_gray(cohort).treatment_sahr
    if not np.isfinite(estimate) or estimate <= 0:
        raise ValueError("The Fine–Gray treatment estimate is invalid.")
    rng = random.Random(seed)
    log_estimates: list[float] = []
    for _ in range(n_bootstrap):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            value = float(analyse_fine_gray(sample).treatment_sahr)
            if np.isfinite(value) and value > 0:
                log_estimates.append(log(value))
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue
    minimum = max(20, int(np.ceil(0.8 * n_bootstrap)))
    if len(log_estimates) < minimum:
        raise ValueError(
            f"Only {len(log_estimates)} of {n_bootstrap} Fine–Gray bootstrap replicates "
            f"were estimable; at least {minimum} are required. Review arm sizes, "
            "event support, and model stability."
        )
    draws = np.asarray(log_estimates, dtype=float)
    lower, upper = np.quantile(draws, [0.025, 0.975])
    return FineGrayBootstrapResult(
        estimate=float(estimate),
        standard_error_log_sahr=float(np.std(draws, ddof=1)),
        ci_lower=float(np.exp(lower)),
        ci_upper=float(np.exp(upper)),
        requested_replicates=n_bootstrap,
        successful_replicates=len(log_estimates),
        failed_replicates=n_bootstrap - len(log_estimates),
    )


def standardize_fine_gray_risks(
    cohort: list[Patient] | None = None,
    horizon_days: int = YEAR,
) -> FineGrayStandardizedResult:
    """Estimate covariate-standardized absolute risks from the fitted Fine–Gray model."""
    if horizon_days <= 0:
        raise ValueError("horizon_days must be a positive integer.")
    patients = cohort if cohort is not None else make_cohort()
    fitted = analyse_fine_gray(patients)
    rows = _rows(patients)
    times = np.asarray([row[0] for row in rows], dtype=float)
    status = np.asarray([row[1] for row in rows], dtype=int)
    x = np.vstack([row[2] for row in rows])
    beta = np.asarray([log(item.subdistribution_hazard_ratio) for item in fitted.coefficients])
    censor_g = _censor_survival(times, status)
    censor_times = sorted(censor_g)
    cumulative_hazard = 0.0
    for time in np.unique(times[(status == 1) & (times <= horizon_days)]):
        competing_before = (status == 2) & (times < time)
        risk_mask = (times >= time) | competing_before
        weights = np.ones(len(times), dtype=float)
        g_time = _g_at(float(time), censor_times, censor_g)
        for index in np.flatnonzero(competing_before):
            weights[index] = min(1.0, g_time / _g_at(float(times[index]), censor_times, censor_g))
        risk_sum = float(np.sum(weights[risk_mask] * np.exp(np.clip(x[risk_mask] @ beta, -35.0, 35.0))))
        event_count = int(np.sum((times == time) & (status == 1)))
        if not np.isfinite(risk_sum) or risk_sum <= 0:
            raise ValueError("Fine–Gray baseline hazard risk set is numerically unstable.")
        cumulative_hazard += event_count / risk_sum
    treated_x = x.copy()
    comparator_x = x.copy()
    treated_x[:, 0] = 1.0
    comparator_x[:, 0] = 0.0
    treated_lp = np.clip(treated_x @ beta, -35.0, 35.0)
    comparator_lp = np.clip(comparator_x @ beta, -35.0, 35.0)
    treated_risk = float(np.mean(1.0 - np.exp(-cumulative_hazard * np.exp(treated_lp))))
    comparator_risk = float(np.mean(1.0 - np.exp(-cumulative_hazard * np.exp(comparator_lp))))
    if not all(np.isfinite(v) and 0.0 <= v <= 1.0 for v in (treated_risk, comparator_risk)):
        raise ValueError("Standardized Fine–Gray risks are outside the valid probability range.")
    return FineGrayStandardizedResult(
        n=len(rows), horizon_days=int(horizon_days), treated_risk=treated_risk,
        comparator_risk=comparator_risk, risk_difference=treated_risk - comparator_risk,
        baseline_cumulative_subdistribution_hazard=float(cumulative_hazard),
    )


def bootstrap_standardized_fine_gray_risks(
    cohort: list[Patient],
    horizon_days: int = YEAR,
    n_bootstrap: int = 100,
    seed: int = 20261215,
) -> FineGrayStandardizedBootstrapResult:
    """Patient-level bootstrap for counterfactual standardized absolute risks.

    Each replicate resamples patients and refits the Fine–Gray regression,
    censoring weights, and baseline subdistribution hazard before averaging
    both counterfactual treatment risks over that replicate's sampled cohort.
    """
    if n_bootstrap < 20:
        raise ValueError("n_bootstrap must be at least 20.")
    if len(cohort) < 60:
        raise ValueError("At least 60 patients are required for standardized Fine–Gray bootstrap inference.")
    if horizon_days <= 0:
        raise ValueError("horizon_days must be a positive integer.")
    rng = random.Random(seed)
    treated: list[float] = []
    comparator: list[float] = []
    differences: list[float] = []
    for _ in range(n_bootstrap):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            estimate = standardize_fine_gray_risks(sample, horizon_days=horizon_days)
            values = (estimate.treated_risk, estimate.comparator_risk, estimate.risk_difference)
            if all(np.isfinite(value) for value in values):
                treated.append(values[0])
                comparator.append(values[1])
                differences.append(values[2])
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue
    minimum = max(20, int(np.ceil(0.8 * n_bootstrap)))
    if len(treated) < minimum:
        raise ValueError(
            f"Only {len(treated)} of {n_bootstrap} standardized Fine–Gray bootstrap replicates "
            f"were estimable; at least {minimum} are required. Review arm sizes, event support, "
            "and model stability."
        )
    t = np.asarray(treated, dtype=float)
    c = np.asarray(comparator, dtype=float)
    d = np.asarray(differences, dtype=float)
    tlo, thi = np.quantile(t, [0.025, 0.975])
    clo, chi = np.quantile(c, [0.025, 0.975])
    dlo, dhi = np.quantile(d, [0.025, 0.975])
    return FineGrayStandardizedBootstrapResult(
        treated_ci_lower=float(tlo), treated_ci_upper=float(thi),
        comparator_ci_lower=float(clo), comparator_ci_upper=float(chi),
        risk_difference_ci_lower=float(dlo), risk_difference_ci_upper=float(dhi),
        treated_standard_error=float(np.std(t, ddof=1)),
        comparator_standard_error=float(np.std(c, ddof=1)),
        risk_difference_standard_error=float(np.std(d, ddof=1)),
        requested_replicates=n_bootstrap, successful_replicates=len(treated),
        failed_replicates=n_bootstrap - len(treated),
    )


@dataclass(frozen=True)
class FineGrayTimeVaryingEstimate:
    day: int
    subdistribution_hazard_ratio: float
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class FineGrayTimeVaryingResult:
    n: int
    mace_events: int
    interaction_coefficient: float
    likelihood_ratio_statistic: float
    likelihood_ratio_p_value: float
    estimates: tuple[FineGrayTimeVaryingEstimate, ...]
    converged: bool
    iterations: int
    warnings: tuple[str, ...]


def _time_varying_likelihood(beta, times, status, x, censor_times, censor_g):
    """Fine–Gray partial likelihood with treatment × centred log-time interaction."""
    loglik = 0.0
    gradient = np.zeros(len(beta))
    information = np.zeros((len(beta), len(beta)))
    for time in np.unique(times[status == 1]):
        events = (times == time) & (status == 1)
        competing_before = (status == 2) & (times < time)
        risk_mask = (times >= time) | competing_before
        time_log = log((float(time) + 1.0) / 180.0)
        x_time = np.column_stack((x, x[:, 0] * time_log))
        eta = np.clip(x_time @ beta, -35.0, 35.0)
        risk_score = np.exp(eta)
        weights = np.ones(len(times), dtype=float)
        g_time = _g_at(float(time), censor_times, censor_g)
        for index in np.flatnonzero(competing_before):
            weights[index] = min(1.0, g_time / _g_at(float(times[index]), censor_times, censor_g))
        weighted_risk = weights[risk_mask] * risk_score[risk_mask]
        xr = x_time[risk_mask]
        s0 = float(weighted_risk.sum())
        if s0 <= 0 or not np.isfinite(s0):
            raise ValueError("Time-varying Fine–Gray risk set is numerically unstable.")
        mean = (weighted_risk[:, None] * xr).sum(axis=0) / s0
        second = np.einsum("i,ij,ik->jk", weighted_risk, xr, xr) / s0
        d = int(events.sum())
        loglik += float(eta[events].sum()) - d * log(s0)
        gradient += x_time[events].sum(axis=0) - d * mean
        information += d * (second - np.outer(mean, mean))
    return loglik, gradient, information


def analyse_fine_gray_time_varying_treatment(cohort=None, max_iterations=100):
    """Screen treatment non-proportionality with treatment × centred log-time.

    The treatment coefficient is the log-sHR at day 180. The interaction
    changes the treatment log-sHR by gamma × log((t + 1) / 180).
    """
    rows = _rows(cohort if cohort is not None else make_cohort())
    if len(rows) < 60:
        raise ValueError("At least 60 eligible patients are required for time-varying Fine–Gray modelling.")
    times = np.asarray([row[0] for row in rows], dtype=float)
    status = np.asarray([row[1] for row in rows], dtype=int)
    x = np.vstack([row[2] for row in rows])
    mace = int(np.sum(status == 1))
    if mace < 20:
        raise ValueError("At least 20 MACE events are required for time-varying Fine–Gray modelling.")
    if len(np.unique(x[:, 0])) < 2:
        raise ValueError("Both treatment strategies must be represented.")
    censor_g = _censor_survival(times, status)
    censor_times = sorted(censor_g)
    beta = np.zeros(x.shape[1] + 1)
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        old_ll, gradient, information = _time_varying_likelihood(
            beta, times, status, x, censor_times, censor_g
        )
        try:
            step = np.linalg.solve(information, gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Time-varying Fine–Gray information matrix is singular.") from exc
        if not np.all(np.isfinite(step)):
            raise ValueError("Time-varying Fine–Gray model produced a non-finite Newton step.")
        scale = 1.0
        while scale > 1e-7:
            candidate = beta + scale * step
            candidate_ll = _time_varying_likelihood(
                candidate, times, status, x, censor_times, censor_g
            )[0]
            if candidate_ll >= old_ll - 1e-10:
                break
            scale *= 0.5
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Time-varying Fine–Gray model did not converge; inspect event support and model stability.")
    extended_ll, _, information = _time_varying_likelihood(
        beta, times, status, x, censor_times, censor_g
    )
    try:
        covariance = np.linalg.inv(information)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Time-varying Fine–Gray model variance could not be estimated.") from exc
    if not np.all(np.isfinite(covariance)):
        raise ValueError("Time-varying Fine–Gray covariance is not finite.")
    proportional = analyse_fine_gray(cohort)
    null_beta = np.asarray([log(item.subdistribution_hazard_ratio) for item in proportional.coefficients])
    null_ll = _likelihood(null_beta, times, status, x, censor_times, censor_g)[0]
    lr = max(0.0, 2.0 * (extended_ll - null_ll))
    p_value = float(erfc(sqrt(lr / 2.0)))
    estimates = []
    for day in (90, 180, 365):
        time_log = log((float(day) + 1.0) / 180.0)
        contrast = np.zeros(len(beta))
        contrast[0] = 1.0
        contrast[-1] = time_log
        log_hr = float(contrast @ beta)
        variance = float(contrast @ covariance @ contrast)
        if not np.isfinite(variance) or variance <= 0:
            raise ValueError("Time-specific Fine–Gray standard error is invalid.")
        se = sqrt(variance)
        estimates.append(FineGrayTimeVaryingEstimate(
            day=day,
            subdistribution_hazard_ratio=exp(float(np.clip(log_hr, -35.0, 35.0))),
            ci_lower=exp(float(np.clip(log_hr - 1.96 * se, -35.0, 35.0))),
            ci_upper=exp(float(np.clip(log_hr + 1.96 * se, -35.0, 35.0))),
        ))
    return FineGrayTimeVaryingResult(
        n=len(rows), mace_events=mace, interaction_coefficient=float(beta[-1]),
        likelihood_ratio_statistic=lr, likelihood_ratio_p_value=p_value,
        estimates=tuple(estimates), converged=True, iterations=iterations,
        warnings=(
            "This is a one-degree-of-freedom treatment × centred log-time sensitivity, not a global test of proportional subdistribution hazards.",
            "Time-specific sHRs use model-based Wald intervals and do not account for censoring-weight estimation uncertainty.",
            "The Breslow weighted risk-set implementation is simplified; ties, model misspecification, informative censoring and unmeasured confounding remain.",
            "The interaction test is exploratory, not an automatic model-selection rule; report absolute CIFs alongside it.",
            "The synthetic cohort is illustrative, not clinical evidence.",
        ),
    )
