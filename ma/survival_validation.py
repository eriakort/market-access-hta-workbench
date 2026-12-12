"""Right-censored IPD parametric survival fitting and model validation.

Fits exponential and Weibull models by maximum likelihood using event indicators
and optional delayed-entry times. This is a compact teaching implementation;
it is not a substitute for specialist survival software or clinical review.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import exp, log, sqrt
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class IPDSurvivalFit:
    family: str
    parameters: dict[str, float]
    log_likelihood: float
    aic: float
    bic: float
    n: int
    events: int
    covariance_log_parameters: tuple[tuple[float, ...], ...] | None
    convergence_warning: str
    parameter_names: tuple[str, ...]

    def survival(self, times: Sequence[float]) -> np.ndarray:
        t = np.asarray(times, dtype=float)
        if not np.isfinite(t).all() or (t < 0).any():
            raise ValueError("prediction times must be finite and non-negative")
        if self.family == "exponential":
            return np.exp(-self.parameters["rate"] * t)
        scale, shape = self.parameters["scale"], self.parameters["shape"]
        return np.exp(-np.power(t / scale, shape))


def _validate_ipd(times, events, entry):
    t = np.asarray(times, dtype=float)
    e = np.asarray(events)
    if t.ndim != 1 or e.ndim != 1 or len(t) != len(e) or len(t) < 5:
        raise ValueError("provide at least five paired follow-up times and event indicators")
    if not np.isfinite(t).all() or (t <= 0).any():
        raise ValueError("follow-up times must be finite and positive")
    if not np.isin(e, [0, 1, False, True]).all():
        raise ValueError("event indicators must contain only 1 (event) or 0 (censored)")
    e = e.astype(int)
    if e.sum() < 2:
        raise ValueError("at least two observed events are required")
    if entry is None:
        a = np.zeros_like(t)
    else:
        a = np.asarray(entry, dtype=float)
        if a.shape != t.shape or not np.isfinite(a).all() or (a < 0).any() or (a >= t).any():
            raise ValueError("entry times must be finite, non-negative, and less than follow-up")
    return t, e, a


def _nll(x, family, t, e, entry):
    try:
        if family == "exponential":
            rate = exp(float(x[0]))
            log_h = np.log(rate) * e
            cum = rate * t
            entry_cum = rate * entry
            ll = np.sum(e * np.log(rate) - cum + entry_cum)
        else:
            scale, shape = exp(float(x[0])), exp(float(x[1]))
            log_t = np.log(t)
            z = np.power(t / scale, shape)
            z0 = np.power(entry / scale, shape)
            ll = np.sum(e * (np.log(shape) - np.log(scale) +
                             (shape - 1.0) * (log_t - np.log(scale))) - z + z0)
        return float(-ll) if np.isfinite(ll) else float("inf")
    except (OverflowError, ValueError, FloatingPointError):
        return float("inf")


def _hessian(fun, x):
    n = len(x)
    h = 1e-4
    out = np.zeros((n, n), dtype=float)
    f0 = fun(x)
    for i in range(n):
        ei = np.zeros(n); ei[i] = h
        out[i, i] = (fun(x + ei) - 2 * f0 + fun(x - ei)) / h**2
        for j in range(i + 1, n):
            ej = np.zeros(n); ej[j] = h
            value = (fun(x + ei + ej) - fun(x + ei - ej) -
                     fun(x - ei + ej) + fun(x - ei - ej)) / (4 * h**2)
            out[i, j] = out[j, i] = value
    return out


def fit_ipd_survival(times: Sequence[float], events: Sequence[int],
                     family: str = "weibull", *,
                     entry_times: Sequence[float] | None = None,
                     max_iterations: int = 2000) -> IPDSurvivalFit:
    """Maximum-likelihood fit to right-censored individual patient data.

    Supports exponential and Weibull distributions and optional delayed entry.
    AIC/BIC are in-sample fit criteria, not evidence that a family extrapolates
    plausibly. Covariance is the inverse observed information in log parameters.
    """
    t, e, entry = _validate_ipd(times, events, entry_times)
    if family not in {"exponential", "weibull"}:
        raise ValueError("family must be exponential or weibull")
    if isinstance(max_iterations, bool) or int(max_iterations) != max_iterations or max_iterations < 10:
        raise ValueError("max_iterations must be an integer of at least 10")
    median = max(float(np.median(t)), 1e-3)
    x = (np.array([log(max(e.sum() / t.sum(), 1e-5))]) if family == "exponential"
         else np.array([log(median), 0.0]))
    step = np.full(len(x), 0.5)
    objective = lambda z: _nll(z, family, t, e, entry)
    best = objective(x)
    iterations = 0
    for iterations in range(int(max_iterations)):
        improved = False
        for j in range(len(x)):
            for direction in (-1.0, 1.0):
                candidate = x.copy()
                candidate[j] = np.clip(candidate[j] + direction * step[j], -12, 12)
                value = objective(candidate)
                if value < best:
                    x, best, improved = candidate, value, True
        if not improved:
            step *= 0.65
        if np.max(step) < 1e-6:
            break
    if not np.isfinite(best):
        raise ValueError("IPD likelihood optimisation failed; inspect the data")
    k = len(x)
    loglik = -best
    aic = 2 * k - 2 * loglik
    bic = k * log(len(t)) - 2 * loglik
    hessian = _hessian(objective, x)
    covariance = None
    warning = ""
    try:
        eigenvalues = np.linalg.eigvalsh(hessian)
        if np.min(eigenvalues) <= 1e-8:
            raise np.linalg.LinAlgError("observed information is not positive definite")
        cov = np.linalg.inv(hessian)
        if not np.isfinite(cov).all():
            raise np.linalg.LinAlgError("non-finite covariance")
        covariance = tuple(tuple(float(v) for v in row) for row in cov)
    except np.linalg.LinAlgError:
        warning = "Observed-information covariance was not estimable; do not report Wald uncertainty."
    if family == "exponential":
        params, names = {"rate": exp(float(x[0]))}, ("log_rate",)
    else:
        params = {"scale": exp(float(x[0])), "shape": exp(float(x[1]))}
        names = ("log_scale", "log_shape")
    return IPDSurvivalFit(
        family, params, loglik, aic, bic, len(t), int(e.sum()),
        covariance, warning, names,
    )


def compare_ipd_survival_models(times, events, *, entry_times=None):
    """Fit exponential and Weibull models and rank by AIC (descriptive only)."""
    fits = [
        fit_ipd_survival(times, events, family, entry_times=entry_times)
        for family in ("exponential", "weibull")
    ]
    return tuple(sorted(fits, key=lambda fit: fit.aic))


def sample_fitted_parameters(fit: IPDSurvivalFit, *, draws: int = 1000,
                             seed: int = 2026) -> np.ndarray:
    """Draw correlated log-parameter values from observed-information covariance.

    This asymptotic normal approximation is available only when the observed
    information is positive definite. It excludes model-family uncertainty.
    """
    if fit.covariance_log_parameters is None:
        raise ValueError("parameter covariance is unavailable for this fit")
    if isinstance(draws, bool) or int(draws) != draws or not 100 <= draws <= 10000:
        raise ValueError("draws must be an integer from 100 to 10,000")
    if isinstance(seed, bool) or int(seed) != seed or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer from 0 to 4,294,967,295")
    means = ([log(fit.parameters["rate"])] if fit.family == "exponential" else
             [log(fit.parameters["scale"]), log(fit.parameters["shape"])])
    rng = np.random.default_rng(int(seed))
    return rng.multivariate_normal(means, np.asarray(fit.covariance_log_parameters),
                                   size=int(draws), check_valid="raise")


def ipd_fit_to_scenario_curve(fit: IPDSurvivalFit) -> dict:
    """Return a curve specification and covariance payload for joint PSM PSA.

    The covariance is the observed-information covariance on log parameters,
    ordered as required by the nested uncertainty engine. This helper refuses
    to fabricate uncertainty when the Hessian was not estimable.
    """
    if not isinstance(fit, IPDSurvivalFit):
        raise TypeError("fit must be an IPDSurvivalFit")
    if fit.family not in {"exponential", "weibull"}:
        raise ValueError("IPD scenario transfer supports exponential and Weibull fits only")
    if fit.covariance_log_parameters is None:
        raise ValueError("observed-information covariance is unavailable for this fit")
    expected_names = ("log_rate",) if fit.family == "exponential" else ("log_scale", "log_shape")
    if tuple(fit.parameter_names) != expected_names:
        raise ValueError("fit parameter order does not match the supported covariance schema")
    matrix = np.asarray(fit.covariance_log_parameters, dtype=float)
    expected_shape = (len(expected_names), len(expected_names))
    if matrix.shape != expected_shape or not np.isfinite(matrix).all():
        raise ValueError("fit covariance has invalid dimensions or non-finite values")
    if not np.allclose(matrix, matrix.T, atol=1e-10):
        raise ValueError("fit covariance must be symmetric")
    if np.min(np.linalg.eigvalsh(matrix)) <= 0:
        raise ValueError("fit covariance must be positive definite")
    return {
        "curve": {
            "family": fit.family,
            "parameters": {key: float(value) for key, value in fit.parameters.items()},
        },
        "parameter_covariance": matrix.tolist(),
        "covariance_scale": "log_parameters",
        "source": "right-censored IPD maximum-likelihood fit; observed-information covariance",
        "fit_statistics": {
            "log_likelihood": float(fit.log_likelihood),
            "aic": float(fit.aic),
            "bic": float(fit.bic),
            "n": int(fit.n),
            "events": int(fit.events),
        },
    }
