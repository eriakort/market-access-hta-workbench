"""Covariate-adjusted Cox proportional-hazards analysis for the synthetic RWE cohort.

Uses Efron handling of tied event times and model-based Wald intervals. The
proportional-hazards screen is an exploratory residual-time trend diagnostic,
not a substitute for graphical and formal model assessment.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import erfc, exp, log, sqrt
import random

import numpy as np

from ma.rwe import ADMIN_END, YEAR, Patient, make_cohort


@dataclass(frozen=True)
class CoxCoefficient:
    covariate: str
    hazard_ratio: float
    ci_lower: float
    ci_upper: float
    standard_error: float
    p_value: float
    robust_standard_error: float
    robust_ci_lower: float
    robust_ci_upper: float
    robust_p_value: float


@dataclass(frozen=True)
class PHDiagnostic:
    covariate: str
    residual_time_correlation: float
    p_value: float
    possible_violation: bool
    residual_points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class CoxInfluenceDiagnostic:
    covariate: str
    maximum_absolute_dfbeta: float
    flagged_records: int
    screening_threshold: float


@dataclass(frozen=True)
class CoxFunctionalFormDiagnostic:
    covariate: str
    likelihood_ratio_statistic: float
    degrees_of_freedom: int
    p_value: float
    possible_nonlinearity: bool


@dataclass(frozen=True)
class CoxResidualDiagnostic:
    maximum_absolute_martingale: float
    median_absolute_deviance: float
    flagged_deviance_records: int
    screening_threshold: float
    points: tuple[tuple[float, float, float], ...]


@dataclass(frozen=True)
class CoxCalibrationGroup:
    group: int
    n: int
    predicted_net_risk: float
    observed_km_net_risk: float


@dataclass(frozen=True)
class CoxCalibrationSummary:
    mean_predicted_net_risk: float
    observed_km_net_risk: float
    calibration_in_large_difference: float
    calibration_slope: float
    calibration_slope_ci_lower: float
    calibration_slope_ci_upper: float


@dataclass(frozen=True)
class CoxTimeVaryingEstimate:
    day: int
    hazard_ratio: float
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class CoxTimeVaryingResult:
    interaction_coefficient: float
    interaction_standard_error: float
    likelihood_ratio_statistic: float
    p_value: float
    possible_time_varying_effect: bool
    estimates: tuple[CoxTimeVaryingEstimate, ...]


@dataclass(frozen=True)
class CoxResult:
    n: int
    events: int
    coefficients: tuple[CoxCoefficient, ...]
    diagnostics: tuple[PHDiagnostic, ...]
    functional_form_diagnostics: tuple[CoxFunctionalFormDiagnostic, ...]
    influence_diagnostics: tuple[CoxInfluenceDiagnostic, ...]
    residual_diagnostics: CoxResidualDiagnostic
    calibration: tuple[CoxCalibrationGroup, ...]
    calibration_summary: CoxCalibrationSummary
    time_varying_treatment: CoxTimeVaryingResult
    converged: bool
    iterations: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class CoxBootstrapResult:
    estimate: float
    standard_error_log_hr: float
    ci_lower: float
    ci_upper: float
    requested_replicates: int
    successful_replicates: int
    failed_replicates: int


_COVARIATES = ("Treatment", "Age per 10 years", "Female", "HbA1c", "Prior CVD", "Visits per 5")

def _rows(cohort: list[Patient]) -> list[tuple[float, int, np.ndarray]]:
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
        censor_day = min(float(ADMIN_END), float(p.end_day), index + YEAR)
        if p.competing_event_day is not None:
            censor_day = min(censor_day, float(p.competing_event_day))
        if p.gap:
            gap_start, gap_end = p.gap
            if gap_start <= index < gap_end:
                continue
            if gap_start > index:
                censor_day = min(censor_day, float(gap_start))
        if censor_day <= index:
            continue
        event = int(p.event_day is not None and index <= p.event_day <= censor_day
                    and (p.competing_event_day is None
                         or p.event_day < p.competing_event_day))
        stop = float(p.event_day) - index if event else censor_day - index
        if stop <= 0:
            continue
        x = np.array([
            float(treatment), (p.age - 60.0) / 10.0, float(p.female),
            p.hba1c - 8.0, float(p.prior_cvd), p.visits / 5.0,
        ], dtype=float)
        rows.append((stop, event, x))
    return rows


def _likelihood(beta: np.ndarray, times: np.ndarray, events: np.ndarray,
                x: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    eta = np.clip(x @ beta, -40.0, 40.0)
    risk = np.exp(eta)
    loglik = 0.0
    gradient = np.zeros(x.shape[1])
    information = np.zeros((x.shape[1], x.shape[1]))
    for time in np.unique(times[events == 1]):
        event_mask = (times == time) & (events == 1)
        risk_mask = times >= time
        d = int(event_mask.sum())
        event_x = x[event_mask]
        loglik += float(np.sum(eta[event_mask]))
        gradient += event_x.sum(axis=0)
        s0 = float(risk[risk_mask].sum())
        s1 = (risk[risk_mask, None] * x[risk_mask]).sum(axis=0)
        s2 = np.einsum("i,ij,ik->jk", risk[risk_mask], x[risk_mask], x[risk_mask])
        e0 = float(risk[event_mask].sum())
        e1 = (risk[event_mask, None] * event_x).sum(axis=0)
        e2 = np.einsum("i,ij,ik->jk", risk[event_mask], event_x, event_x)
        for l in range(d):
            fraction = l / d
            denom = s0 - fraction * e0
            mean = (s1 - fraction * e1) / denom
            second = (s2 - fraction * e2) / denom
            loglik -= log(denom)
            gradient -= mean
            information += second - np.outer(mean, mean)
    return loglik, gradient, information




def _maximise_partial_likelihood(times: np.ndarray, events: np.ndarray, x: np.ndarray,
                                 max_iterations: int = 100) -> tuple[float, np.ndarray]:
    """Fit a Cox partial-likelihood design and return maximised log likelihood."""
    beta = np.zeros(x.shape[1])
    converged = False
    for _ in range(max_iterations):
        _, gradient, information = _likelihood(beta, times, events, x)
        try:
            step = np.linalg.solve(information, gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Functional-form sensitivity model has a singular information matrix.") from exc
        if not np.all(np.isfinite(step)):
            raise ValueError("Functional-form sensitivity model produced a non-finite Newton step.")
        old_ll = _likelihood(beta, times, events, x)[0]
        scale = 1.0
        candidate = beta.copy()
        while scale > 1e-7:
            candidate = beta + scale * step
            if _likelihood(candidate, times, events, x)[0] >= old_ll - 1e-10:
                break
            scale *= 0.5
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Functional-form sensitivity model did not converge.")
    loglik = _likelihood(beta, times, events, x)[0]
    return float(loglik), beta


def _functional_form_diagnostics(times: np.ndarray, events: np.ndarray,
                                 x: np.ndarray, linear_loglik: float
                                 ) -> tuple[CoxFunctionalFormDiagnostic, ...]:
    """Compare linear terms with one-quadratic-term alternatives for continuous covariates."""
    diagnostics = []
    for index, name in ((1, "Age per 10 years"), (3, "HbA1c"), (5, "Visits per 5")):
        expanded = np.column_stack((x, np.square(x[:, index])))
        alternative_loglik, _ = _maximise_partial_likelihood(times, events, expanded)
        statistic = max(0.0, 2.0 * (alternative_loglik - linear_loglik))
        # For one added quadratic term, chi-square(1) survival is erfc(sqrt(stat/2)).
        p_value = float(erfc(sqrt(statistic / 2.0)))
        diagnostics.append(CoxFunctionalFormDiagnostic(
            covariate=name,
            likelihood_ratio_statistic=float(statistic),
            degrees_of_freedom=1,
            p_value=p_value,
            possible_nonlinearity=bool(p_value < 0.05),
        ))
    return tuple(diagnostics)


def _time_varying_treatment_likelihood(beta: np.ndarray, times: np.ndarray,
                                          events: np.ndarray, x: np.ndarray
                                          ) -> tuple[float, np.ndarray, np.ndarray]:
    """Efron Cox partial likelihood with treatment-by-log-time interaction."""
    width = x.shape[1] + 1
    loglik = 0.0
    gradient = np.zeros(width)
    information = np.zeros((width, width))
    for time in np.unique(times[events == 1]):
        event_mask = (times == time) & (events == 1)
        risk_mask = times >= time
        log_time = log(float(time) + 1.0)
        z = np.column_stack((x, x[:, 0] * log_time))
        eta = np.clip(z @ beta, -40.0, 40.0)
        risk = np.exp(eta)
        d = int(event_mask.sum())
        event_z = z[event_mask]
        loglik += float(np.sum(eta[event_mask]))
        gradient += event_z.sum(axis=0)
        s0 = float(risk[risk_mask].sum())
        s1 = (risk[risk_mask, None] * z[risk_mask]).sum(axis=0)
        s2 = np.einsum("i,ij,ik->jk", risk[risk_mask], z[risk_mask], z[risk_mask])
        e0 = float(risk[event_mask].sum())
        e1 = (risk[event_mask, None] * event_z).sum(axis=0)
        e2 = np.einsum("i,ij,ik->jk", risk[event_mask], event_z, event_z)
        for tied_index in range(d):
            fraction = tied_index / d
            denominator = s0 - fraction * e0
            mean = (s1 - fraction * e1) / denominator
            second = (s2 - fraction * e2) / denominator
            loglik -= log(denominator)
            gradient -= mean
            information += second - np.outer(mean, mean)
    return loglik, gradient, information


def _time_varying_treatment_sensitivity(times: np.ndarray, events: np.ndarray,
                                       x: np.ndarray, proportional_loglik: float
                                       ) -> CoxTimeVaryingResult:
    """Fit one prespecified treatment-by-log(time+1) interaction."""
    beta = np.zeros(x.shape[1] + 1)
    converged = False
    for _ in range(100):
        _, gradient, information = _time_varying_treatment_likelihood(
            beta, times, events, x
        )
        try:
            step = np.linalg.solve(information, gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Time-varying treatment sensitivity model is singular.") from exc
        old_ll = _time_varying_treatment_likelihood(beta, times, events, x)[0]
        scale = 1.0
        candidate = beta.copy()
        while scale > 1e-7:
            candidate = beta + scale * step
            if _time_varying_treatment_likelihood(candidate, times, events, x)[0] >= old_ll - 1e-10:
                break
            scale *= 0.5
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Time-varying treatment sensitivity model did not converge.")
    extended_ll, _, information = _time_varying_treatment_likelihood(
        beta, times, events, x
    )
    try:
        covariance = np.linalg.inv(information)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Time-varying treatment sensitivity variance is singular.") from exc
    variance = float(covariance[-1, -1])
    if not np.isfinite(variance) or variance <= 0:
        raise ValueError("Time-varying treatment interaction variance is invalid.")
    statistic = max(0.0, 2.0 * (extended_ll - proportional_loglik))
    p_value = float(erfc(sqrt(statistic / 2.0)))
    estimates = []
    for day in (90, 180, 365):
        contrast = np.zeros(len(beta))
        contrast[0] = 1.0
        contrast[-1] = log(float(day) + 1.0)
        log_hr = float(contrast @ beta)
        se = sqrt(max(0.0, float(contrast @ covariance @ contrast)))
        estimates.append(CoxTimeVaryingEstimate(
            day=day,
            hazard_ratio=exp(float(np.clip(log_hr, -40.0, 40.0))),
            ci_lower=exp(float(np.clip(log_hr - 1.96 * se, -40.0, 40.0))),
            ci_upper=exp(float(np.clip(log_hr + 1.96 * se, -40.0, 40.0))),
        ))
    return CoxTimeVaryingResult(
        interaction_coefficient=float(beta[-1]),
        interaction_standard_error=sqrt(variance),
        likelihood_ratio_statistic=float(statistic),
        p_value=p_value,
        possible_time_varying_effect=bool(p_value < 0.05),
        estimates=tuple(estimates),
    )


def _score_residuals(beta: np.ndarray, times: np.ndarray, events: np.ndarray,
                    x: np.ndarray) -> np.ndarray:
    """Return patient-level score residuals using Efron tie handling."""
    eta = np.clip(x @ beta, -40.0, 40.0)
    risk = np.exp(eta)
    scores = np.zeros_like(x)
    for time in np.unique(times[events == 1]):
        event_mask = (times == time) & (events == 1)
        risk_mask = times >= time
        d = int(event_mask.sum())
        scores[event_mask] += x[event_mask]
        s0 = float(risk[risk_mask].sum())
        e0 = float(risk[event_mask].sum())
        s1 = (risk[risk_mask, None] * x[risk_mask]).sum(axis=0)
        e1 = (risk[event_mask, None] * x[event_mask]).sum(axis=0)
        for tied_event_index in range(d):
            fraction = tied_event_index / d
            denominator = s0 - fraction * e0
            mean = (s1 - fraction * e1) / denominator
            adjusted_risk = risk[risk_mask] * (
                1.0 - fraction * event_mask[risk_mask].astype(float)
            )
            scores[risk_mask] -= (
                adjusted_risk[:, None] * (x[risk_mask] - mean) / denominator
            )
    return scores


def _robust_covariance(beta: np.ndarray, times: np.ndarray, events: np.ndarray,
                       x: np.ndarray, information: np.ndarray) -> np.ndarray:
    """Patient-level sandwich covariance using Efron-consistent score residuals."""
    scores = _score_residuals(beta, times, events, x)
    try:
        bread = np.linalg.inv(information)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Robust Cox variance could not be estimated because information is singular.") from exc
    meat = scores.T @ scores
    covariance = bread @ meat @ bread
    covariance = (covariance + covariance.T) / 2.0
    if not np.all(np.isfinite(covariance)):
        raise ValueError("Robust Cox variance produced non-finite values.")
    return covariance


def _schoenfeld_residuals(beta: np.ndarray, times: np.ndarray,
                           events: np.ndarray, x: np.ndarray
                           ) -> tuple[np.ndarray, np.ndarray]:
    """Return event-time mean Schoenfeld residuals using Efron tie handling.

    For tied failures, average expected covariates over Efron's fractional
    risk sets to align the residual calculation with the fitted Cox model.
    """
    eta = np.clip(x @ beta, -40.0, 40.0)
    risk = np.exp(eta)
    residuals, log_times = [], []
    for time in np.unique(times[events == 1]):
        event_mask = (times == time) & (events == 1)
        risk_mask = times >= time
        d = int(event_mask.sum())
        s0 = float(risk[risk_mask].sum())
        s1 = (risk[risk_mask, None] * x[risk_mask]).sum(axis=0)
        e0 = float(risk[event_mask].sum())
        e1 = (risk[event_mask, None] * x[event_mask]).sum(axis=0)
        expected = np.zeros(x.shape[1], dtype=float)
        for tied_event_index in range(d):
            fraction = tied_event_index / d
            expected += ((s1 - fraction * e1) / (s0 - fraction * e0)) / d
        residuals.append(x[event_mask].mean(axis=0) - expected)
        log_times.append(log(float(time) + 1.0))
    return np.vstack(residuals), np.asarray(log_times)


def analyse_cox(cohort: list[Patient] | None = None, max_iterations: int = 100) -> CoxResult:
    """Fit an adjusted Cox model; raises ValueError for unsupported/unstable fits."""
    rows = _rows(cohort if cohort is not None else make_cohort())
    if len(rows) < 40:
        raise ValueError("At least 40 eligible patients are required for Cox modelling.")
    times = np.asarray([r[0] for r in rows], dtype=float)
    events = np.asarray([r[1] for r in rows], dtype=int)
    x = np.vstack([r[2] for r in rows])
    event_count = int(events.sum())
    if event_count < 20:
        raise ValueError("At least 20 observed events are required for this adjusted Cox model.")
    if len(np.unique(x[:, 0])) < 2:
        raise ValueError("Both treatment strategies must be represented.")
    beta = np.zeros(x.shape[1])
    converged = False
    information = None
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        _, gradient, information = _likelihood(beta, times, events, x)
        try:
            step = np.linalg.solve(information, gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Cox model information matrix is singular; simplify covariates or inspect overlap.") from exc
        if not np.all(np.isfinite(step)):
            raise ValueError("Cox model produced a non-finite Newton step.")
        scale = 1.0
        old_ll = _likelihood(beta, times, events, x)[0]
        while scale > 1e-7:
            candidate = beta + scale * step
            if _likelihood(candidate, times, events, x)[0] >= old_ll - 1e-10:
                break
            scale *= 0.5
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Cox model did not converge; inspect sparse covariate patterns and proportional-hazards assumptions.")
    linear_loglik, _, information = _likelihood(beta, times, events, x)
    functional_form_diagnostics = _functional_form_diagnostics(
        times, events, x, linear_loglik
    )
    time_varying_treatment = _time_varying_treatment_sensitivity(
        times, events, x, linear_loglik
    )
    try:
        covariance = np.linalg.inv(information)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Cox model variance could not be estimated because information is singular.") from exc
    robust_covariance = _robust_covariance(beta, times, events, x, information)
    robust_se = np.sqrt(np.maximum(np.diag(robust_covariance), 0.0))
    se = np.sqrt(np.maximum(np.diag(covariance), 0.0))
    if (not np.all(np.isfinite(se)) or np.any(se <= 0)
            or not np.all(np.isfinite(robust_se)) or np.any(robust_se <= 0)):
        raise ValueError("Cox model produced invalid standard errors.")
    score_residuals = _score_residuals(beta, times, events, x)
    dfbeta = score_residuals @ covariance
    influence_threshold = 2.0 / sqrt(len(rows))
    influence_diagnostics = tuple(
        CoxInfluenceDiagnostic(
            covariate=name,
            maximum_absolute_dfbeta=float(np.max(np.abs(dfbeta[:, i] / se[i]))),
            flagged_records=int(np.sum(np.abs(dfbeta[:, i] / se[i]) > influence_threshold)),
            screening_threshold=float(influence_threshold),
        )
        for i, name in enumerate(_COVARIATES)
    )
    # Breslow baseline cumulative hazard and patient-level martingale/deviance residuals.
    eta = np.clip(x @ beta, -40.0, 40.0)
    risk = np.exp(eta)
    event_times = np.unique(times[events == 1])
    increments = []
    cumulative = 0.0
    cumulative_at_event = []
    for event_time in event_times:
        event_mask = (times == event_time) & (events == 1)
        risk_mask = times >= event_time
        increment = float(event_mask.sum()) / float(risk[risk_mask].sum())
        cumulative += increment
        cumulative_at_event.append(cumulative)
        increments.append(increment)
    baseline_hazard_at_stop = np.zeros(len(rows), dtype=float)
    for index, stop in enumerate(times):
        event_index = int(np.searchsorted(event_times, stop, side="right")) - 1
        if event_index >= 0:
            baseline_hazard_at_stop[index] = cumulative_at_event[event_index]
    expected_events = risk * baseline_hazard_at_stop
    martingale = events.astype(float) - expected_events
    deviance = np.empty(len(rows), dtype=float)
    for index, residual in enumerate(martingale):
        if events[index] == 1:
            term = max(1e-12, 1.0 - residual)
            deviance[index] = np.sign(residual) * sqrt(
                max(0.0, -2.0 * (residual + log(term)))
            )
        else:
            deviance[index] = np.sign(residual) * sqrt(
                max(0.0, -2.0 * residual)
            )
    residual_threshold = 2.0
    residual_diagnostics = CoxResidualDiagnostic(
        maximum_absolute_martingale=float(np.max(np.abs(martingale))),
        median_absolute_deviance=float(np.median(np.abs(deviance))),
        flagged_deviance_records=int(np.sum(np.abs(deviance) > residual_threshold)),
        screening_threshold=residual_threshold,
        points=tuple(
            (float(eta[i]), float(martingale[i]), float(deviance[i]))
            for i in range(len(rows))
        ),
    )

    coefficients = []
    for i, name in enumerate(_COVARIATES):
        z = beta[i] / se[i]
        p = erfc(abs(z) / sqrt(2.0))
        coefficients.append(CoxCoefficient(
            covariate=name, hazard_ratio=exp(float(np.clip(beta[i], -40, 40))),
            ci_lower=exp(float(np.clip(beta[i] - 1.96 * se[i], -40, 40))),
            ci_upper=exp(float(np.clip(beta[i] + 1.96 * se[i], -40, 40))),
            standard_error=float(se[i]), p_value=float(p),
            robust_standard_error=float(robust_se[i]),
            robust_ci_lower=exp(float(np.clip(beta[i] - 1.96 * robust_se[i], -40, 40))),
            robust_ci_upper=exp(float(np.clip(beta[i] + 1.96 * robust_se[i], -40, 40))),
            robust_p_value=float(erfc(abs(beta[i] / robust_se[i]) / sqrt(2.0))),
        ))

    # Event-time Schoenfeld residual trend screen (Pearson correlation with log time).
    residual_matrix, log_time_array = _schoenfeld_residuals(
        beta, times, events, x
    )
    diagnostics = []
    for i, name in enumerate(_COVARIATES):
        values = residual_matrix[:, i]
        if len(values) < 4 or np.std(values) == 0 or np.std(log_time_array) == 0:
            corr, p = 0.0, 1.0
        else:
            corr = float(np.corrcoef(values, log_time_array)[0, 1])
            z = abs(corr) * sqrt(max(1, len(values) - 2))
            p = erfc(z / sqrt(2.0))
        diagnostics.append(PHDiagnostic(
            name, corr, float(p), bool(p < 0.05),
            tuple((float(t), float(value)) for t, value in zip(log_time_array, values)),
        ))
    # Fixed-horizon calibration: model-predicted net risk versus groupwise KM net risk.
    # Competing deaths are censored in both quantities to match the cause-specific Cox estimand.
    horizon = float(YEAR)
    baseline_hazard_horizon = 0.0
    for event_time in np.unique(times[events == 1]):
        if event_time > horizon:
            break
        event_mask = (times == event_time) & (events == 1)
        risk_mask = times >= event_time
        baseline_hazard_horizon += float(event_mask.sum()) / float(risk[risk_mask].sum())
    predicted_risk = 1.0 - np.exp(
        -baseline_hazard_horizon * np.exp(np.clip(eta, -40.0, 40.0))
    )
    ordered = np.argsort(predicted_risk, kind="stable")
    group_count = min(5, len(rows) // 20)
    calibration = []
    for group_index, indices in enumerate(np.array_split(ordered, group_count), start=1):
        group_times = times[indices]
        group_events = events[indices]
        group_survival = 1.0
        group_event_times = np.unique(
            group_times[(group_events == 1) & (group_times <= horizon)]
        )
        for event_time in group_event_times:
            at_risk = int(np.sum(group_times >= event_time))
            event_total = int(np.sum((group_times == event_time) & (group_events == 1)))
            if at_risk:
                group_survival *= 1.0 - event_total / at_risk
        calibration.append(CoxCalibrationGroup(
            group=group_index,
            n=len(indices),
            predicted_net_risk=float(np.mean(predicted_risk[indices])),
            observed_km_net_risk=float(1.0 - group_survival),
        ))

    # Overall one-year calibration-in-the-large and apparent calibration slope.
    # The slope refits the Cox partial likelihood using the original linear predictor
    # as its sole covariate; the baseline hazard remains unspecified.
    overall_survival = 1.0
    for event_time in np.unique(times[(events == 1) & (times <= horizon)]):
        at_risk = int(np.sum(times >= event_time))
        event_total = int(np.sum((times == event_time) & (events == 1)))
        if at_risk:
            overall_survival *= 1.0 - event_total / at_risk
    observed_overall = float(1.0 - overall_survival)
    predicted_overall = float(np.mean(predicted_risk))
    recalibration_design = eta.reshape(-1, 1)
    _, recalibration_beta = _maximise_partial_likelihood(times, events, recalibration_design)
    _, _, recalibration_information = _likelihood(recalibration_beta, times, events, recalibration_design)
    try:
        recalibration_variance = float(np.linalg.inv(recalibration_information)[0, 0])
    except np.linalg.LinAlgError as exc:
        raise ValueError("Cox calibration slope variance could not be estimated.") from exc
    if not np.isfinite(recalibration_variance) or recalibration_variance <= 0:
        raise ValueError("Cox calibration slope variance is invalid.")
    calibration_slope = float(recalibration_beta[0])
    calibration_slope_se = sqrt(recalibration_variance)
    calibration_summary = CoxCalibrationSummary(
        mean_predicted_net_risk=predicted_overall,
        observed_km_net_risk=observed_overall,
        calibration_in_large_difference=observed_overall - predicted_overall,
        calibration_slope=calibration_slope,
        calibration_slope_ci_lower=calibration_slope - 1.96 * calibration_slope_se,
        calibration_slope_ci_upper=calibration_slope + 1.96 * calibration_slope_se,
    )

    warnings = [
        "Hazard ratios are conditional associations from an observational cohort; residual and unmeasured confounding remain possible.",
        "Model-based Wald intervals rely on the Cox model, independent censoring conditional on included covariates, and adequate functional form.",
        "The proportional-hazards screen is an exploratory Schoenfeld-residual time-trend approximation; inspect plots and prespecify formal diagnostics before inference.",
        "Continuous-covariate functional-form checks compare each linear term with a one-degree-of-freedom quadratic alternative using a partial-likelihood ratio test; they are screening diagnostics, not spline modelling or proof of correct functional form.",
        "The patient-level sandwich variance uses Efron-consistent score residuals and an uncorrected large-sample normal approximation; it does not add cluster-robust inference for repeated records or resolve small-sample limitations.",
        "No time-varying covariates, treatment switching, competing-risk estimand, or external validation is implemented.",
        "Martingale residuals use a Breslow baseline-hazard estimate; deviance residuals and |2| screens are exploratory fit diagnostics, not formal goodness-of-fit tests.",
        "Fixed-horizon calibration compares predicted net risk with groupwise Kaplan-Meier net risk; competing deaths are censored, so this is not a real-world cumulative-incidence calibration assessment.",
        "Calibration-in-the-large and calibration slope are apparent, in-sample diagnostics; the slope uses a Cox model with the original linear predictor as its sole covariate and is not optimism-corrected or externally validated.",
        "The treatment time-varying sensitivity adds one treatment-by-log(time+1) interaction; its time-specific hazard ratios are model-based and conditional, not causal effects or a replacement for a prespecified primary model.",
        "The cohort is synthetic and illustrative, not clinical evidence.",
    ]
    if time_varying_treatment.possible_time_varying_effect:
        warnings.append("The one-degree-of-freedom treatment-by-log-time sensitivity is flagged (p<0.05); interpret time-specific hazard ratios cautiously and consider a prespecified time-varying estimand.")
    if any(d.possible_violation for d in diagnostics):
        warnings.append("At least one residual-time trend screen is flagged (p<0.05); investigate proportional-hazards violations and consider time-varying effects.")
    if any(d.flagged_records for d in influence_diagnostics):
        warnings.append("One or more Cox coefficients have records exceeding the approximate 2/sqrt(n) DFBETA screening threshold; inspect influence and data quality without automatic exclusion.")
    if any(d.possible_nonlinearity for d in functional_form_diagnostics):
        warnings.append("At least one continuous-covariate quadratic sensitivity test is flagged (p<0.05); inspect functional form and consider prespecified splines or clinically justified transformations.")
    return CoxResult(len(rows), event_count, tuple(coefficients), tuple(diagnostics),
                     functional_form_diagnostics, influence_diagnostics,
                     residual_diagnostics, tuple(calibration), calibration_summary,
                     time_varying_treatment, converged, iterations, tuple(warnings))


def bootstrap_cox(
    cohort: list[Patient],
    n_bootstrap: int = 100,
    seed: int = 20261214,
) -> CoxBootstrapResult:
    """Patient-level percentile bootstrap for the adjusted treatment HR.

    Resamples original patients, refits the complete Cox model in every
    replicate, and forms percentile limits on the log-HR scale. This captures
    sampling variability from patient resampling, but not model misspecification
    or unmeasured confounding.
    """
    if n_bootstrap < 20:
        raise ValueError("n_bootstrap must be at least 20.")
    if len(cohort) < 60:
        raise ValueError("At least 60 patients are required for Cox bootstrap inference.")
    estimate = float(analyse_cox(cohort).coefficients[0].hazard_ratio)
    if not np.isfinite(estimate) or estimate <= 0:
        raise ValueError("The Cox treatment estimate is invalid.")
    rng = random.Random(seed)
    log_estimates: list[float] = []
    for _ in range(n_bootstrap):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            value = float(analyse_cox(sample).coefficients[0].hazard_ratio)
            if np.isfinite(value) and value > 0:
                log_estimates.append(log(value))
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue
    minimum = max(20, int(np.ceil(0.8 * n_bootstrap)))
    if len(log_estimates) < minimum:
        raise ValueError(
            f"Only {len(log_estimates)} of {n_bootstrap} Cox bootstrap replicates "
            f"were estimable; at least {minimum} are required. Review arm sizes, "
            "event support, and model stability."
        )
    draws = np.asarray(log_estimates, dtype=float)
    lower, upper = np.quantile(draws, [0.025, 0.975])
    return CoxBootstrapResult(
        estimate=estimate,
        standard_error_log_hr=float(np.std(draws, ddof=1)),
        ci_lower=float(np.exp(lower)),
        ci_upper=float(np.exp(upper)),
        requested_replicates=n_bootstrap,
        successful_replicates=len(log_estimates),
        failed_replicates=n_bootstrap - len(log_estimates),
    )
