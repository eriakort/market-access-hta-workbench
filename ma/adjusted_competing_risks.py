"""Generic covariate-adjusted Fine–Gray regression for de-identified IPD.

Educational weighted-Breslow implementation. Competing-event subjects remain in
the subdistribution risk set using estimated inverse censoring weights.
"""
from dataclasses import dataclass
from math import erfc, exp, log, sqrt
import numpy as np


@dataclass(frozen=True)
class AdjustedFineGrayResult:
    n: int
    events: int
    competing_events: int
    censored: int
    coefficients: tuple
    treatment_sahr: float
    treatment_ci: tuple
    standardized_treatment_risk: float
    standardized_comparator_risk: float
    standardized_risk_difference: float
    horizon: float
    warnings: tuple


def _validate(times, status, x, names, treatment_column, horizon):
    t = np.asarray(times, dtype=float)
    s_raw = np.asarray(status)
    design = np.asarray(x, dtype=float)
    if t.ndim != 1 or len(t) < 40 or s_raw.ndim != 1 or len(s_raw) != len(t):
        raise ValueError("Provide at least 40 paired follow-up times and event codes.")
    if not np.isfinite(t).all() or (t <= 0).any():
        raise ValueError("Follow-up times must be finite and positive.")
    try:
        s_float = s_raw.astype(float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Status codes must be 0=censor, 1=event of interest, 2=competing event.") from exc
    if not np.isfinite(s_float).all() or not np.equal(s_float, np.floor(s_float)).all():
        raise ValueError("Status codes must be integer values 0, 1 or 2.")
    s = s_float.astype(int)
    if not set(np.unique(s)).issubset({0, 1, 2}):
        raise ValueError("Status codes must be 0=censor, 1=event of interest, or 2=competing event.")
    if not np.any(s == 1) or not np.any(s == 2):
        raise ValueError("Include at least one event of interest and one competing event; codes are 0, 1, 2.")
    if design.ndim != 2 or design.shape[0] != len(t) or design.shape[1] != len(names):
        raise ValueError("Covariate matrix, names and patient rows do not align.")
    if not np.isfinite(design).all():
        raise ValueError("Covariates must be finite numeric values; encode categories before analysis.")
    if not 0 <= int(treatment_column) < design.shape[1]:
        raise ValueError("Treatment column index is outside the covariate matrix.")
    if len(set(names)) != len(names) or any(not str(n).strip() for n in names):
        raise ValueError("Covariate names must be non-empty and unique.")
    if len(np.unique(design[:, treatment_column])) != 2:
        raise ValueError("Treatment column must contain exactly two values.")
    if not np.isfinite(horizon) or horizon <= 0 or horizon > float(np.max(t)):
        raise ValueError("Horizon must be positive and no later than maximum observed follow-up.")
    if np.linalg.matrix_rank(np.column_stack([np.ones(len(t)), design])) < design.shape[1] + 1:
        raise ValueError("Covariates are collinear or redundant; remove or recode a column.")
    return t, s, design


def _censor_km(t, s):
    g, current = {}, 1.0
    for time in sorted(set(t[s == 0])):
        risk = int(np.sum(t >= time))
        censored = int(np.sum((t == time) & (s == 0)))
        if risk:
            current *= 1.0 - censored / risk
        g[float(time)] = max(current, 1e-5)
    return g


def _g(time, keys, values):
    prior = [v for v in keys if v <= time]
    return values[prior[-1]] if prior else 1.0


def _fit(t, s, x, max_iter=100):
    censor = _censor_km(t, s)
    censor_times = sorted(censor)
    p = x.shape[1]
    beta = np.zeros(p)

    def likelihood(b):
        eta = np.clip(x @ b, -35, 35)
        score = np.exp(eta)
        ll, grad = 0.0, np.zeros(p)
        info = np.zeros((p, p))
        for time in np.unique(t[s == 1]):
            event = (t == time) & (s == 1)
            competing = (s == 2) & (t < time)
            risk = (t >= time) | competing
            weights = np.ones(len(t))
            gt = _g(float(time), censor_times, censor)
            for i in np.flatnonzero(competing):
                weights[i] = min(1.0, gt / _g(float(t[i]), censor_times, censor))
            wr = weights[risk] * score[risk]
            xr = x[risk]
            total = float(wr.sum())
            if not np.isfinite(total) or total <= 0:
                raise ValueError("Fine–Gray risk set is numerically unstable.")
            mean = (wr[:, None] * xr).sum(axis=0) / total
            second = np.einsum("i,ij,ik->jk", wr, xr, xr) / total
            d = int(event.sum())
            ll += float(eta[event].sum()) - d * log(total)
            grad += x[event].sum(axis=0) - d * mean
            info += d * (second - np.outer(mean, mean))
        return ll, grad, info, censor, censor_times

    converged = False
    for _ in range(max_iter):
        old, grad, info, _, _ = likelihood(beta)
        try:
            step = np.linalg.solve(info, grad)
        except np.linalg.LinAlgError as exc:
            raise ValueError("Fine–Gray information matrix is singular; simplify covariates or inspect overlap.") from exc
        scale = 1.0
        while scale > 1e-7:
            candidate = beta + scale * step
            if likelihood(candidate)[0] >= old - 1e-9:
                break
            scale *= 0.5
        if scale <= 1e-7:
            raise ValueError("Fine–Gray optimisation stalled; inspect sparse patterns and event support.")
        beta = candidate
        if np.max(np.abs(scale * step)) < 1e-7:
            converged = True
            break
    if not converged:
        raise ValueError("Fine–Gray model did not converge; simplify covariates or inspect model specification.")
    _, _, info, censor, censor_times = likelihood(beta)
    try:
        cov = np.linalg.inv(info)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Fine–Gray covariance could not be estimated.") from exc
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    if not np.isfinite(se).all() or np.any(se <= 0):
        raise ValueError("Fine–Gray model produced invalid standard errors.")
    return beta, se, censor, censor_times


def fit_adjusted_fine_gray(times, status, covariates, covariate_names, *,
                           treatment_column=0, horizon=None):
    """Fit Fine–Gray regression and g-compute standardized absolute CIF risks.

    Status: 0=censoring, 1=event of interest, 2=competing event. Treatment must
    be binary (0/1); all other columns are numeric, pre-specified covariates.
    Standardized risks average counterfactual predictions over the analysis
    cohort's observed covariate distribution.
    """
    raw_t = np.asarray(times, dtype=float)
    chosen_horizon = float(np.max(raw_t)) if horizon is None else float(horizon)
    t, s, x = _validate(times, status, covariates, covariate_names,
                        treatment_column, chosen_horizon)
    if int(np.sum(s == 1)) < 20:
        raise ValueError("At least 20 events of interest are required for adjusted regression.")
    beta, se, censor, censor_times = _fit(t, s, x)
    event_times = np.unique(t[(s == 1) & (t <= chosen_horizon)])
    cumulative = 0.0
    for time in event_times:
        competing = (s == 2) & (t < time)
        risk = (t >= time) | competing
        weights = np.ones(len(t))
        gt = _g(float(time), censor_times, censor)
        for i in np.flatnonzero(competing):
            weights[i] = min(1.0, gt / _g(float(t[i]), censor_times, censor))
        denom = float(np.sum(weights[risk] * np.exp(np.clip(x[risk] @ beta, -35, 35))))
        if denom <= 0 or not np.isfinite(denom):
            raise ValueError("Baseline subdistribution hazard is unstable.")
        cumulative += int(np.sum((t == time) & (s == 1))) / denom

    treatment_values = np.unique(x[:, treatment_column])
    risks = []
    for value in (1.0, 0.0):
        cf = x.copy()
        cf[:, treatment_column] = value
        lp = np.clip(cf @ beta, -35, 35)
        risk = float(np.mean(1.0 - np.exp(-cumulative * np.exp(lp))))
        risks.append(risk)
    if not all(np.isfinite(v) and 0 <= v <= 1 for v in risks):
        raise ValueError("Standardized absolute risks are outside [0, 1].")
    coefficients = []
    for name, estimate, error in zip(covariate_names, beta, se):
        z = estimate / error
        coefficients.append({
            "covariate": str(name), "sHR": float(exp(float(np.clip(estimate, -35, 35)))),
            "ci_lower": float(exp(float(np.clip(estimate - 1.96 * error, -35, 35)))),
            "ci_upper": float(exp(float(np.clip(estimate + 1.96 * error, -35, 35)))),
            "standard_error": float(error), "p_value": float(erfc(abs(z) / sqrt(2))),
        })
    warnings = (
        "The sHR is not a risk ratio or a cause-specific hazard ratio; report absolute cumulative incidence alongside it.",
        "The weighted Breslow likelihood and estimated censoring weights are educational approximations; censoring-model uncertainty and small-sample corrections are not propagated.",
        "Standardized risks are model-based counterfactual predictions over the observed covariate distribution, not randomized treatment effects.",
        "Causal interpretation requires exchangeability, positivity, correct specification and appropriate handling of informative censoring.",
        "Use only de-identified data with appropriate governance approval; independent statistical validation is required before real-world decision use.",
    )
    return AdjustedFineGrayResult(
        n=len(t), events=int(np.sum(s == 1)), competing_events=int(np.sum(s == 2)),
        censored=int(np.sum(s == 0)), coefficients=tuple(coefficients),
        treatment_sahr=float(coefficients[treatment_column]["sHR"]),
        treatment_ci=(float(coefficients[treatment_column]["ci_lower"]),
                      float(coefficients[treatment_column]["ci_upper"])),
        standardized_treatment_risk=risks[0], standardized_comparator_risk=risks[1],
        standardized_risk_difference=risks[0] - risks[1], horizon=chosen_horizon,
        warnings=warnings,
    )
