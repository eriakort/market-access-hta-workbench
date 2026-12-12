"""Partitioned-survival cost-effectiveness model (numpy-only teaching engine).

The engine uses parametric OS/PFS/Treatment-duration curves, monthly state
occupancy, half-cycle correction and cycle-midpoint discounting. Curve fitting
to digitised KM coordinates is a weighted least-squares calibration exercise,
not individual-patient maximum-likelihood estimation.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import erf, exp, log, pi, sqrt
from typing import Mapping, Sequence

import numpy as np

CURVE_FAMILIES = ("exponential", "weibull", "gompertz", "lognormal")


@dataclass(frozen=True)
class SurvivalCurve:
    family: str
    parameters: Mapping[str, float]

    def survival(self, time_years: Sequence[float] | np.ndarray) -> np.ndarray:
        t = np.asarray(time_years, dtype=float)
        if not np.isfinite(t).all() or (t < 0).any():
            raise ValueError("survival times must be finite and non-negative")
        p = {k: float(v) for k, v in self.parameters.items()}
        if not all(np.isfinite(v) for v in p.values()):
            raise ValueError("curve parameters must be finite")
        if self.family == "exponential":
            rate = p.get("rate", 0.0)
            if rate <= 0:
                raise ValueError("exponential rate must be positive")
            result = np.exp(-rate * t)
        elif self.family == "weibull":
            scale, shape = p.get("scale", 0.0), p.get("shape", 0.0)
            if scale <= 0 or shape <= 0:
                raise ValueError("Weibull scale and shape must be positive")
            result = np.exp(-np.power(t / scale, shape))
        elif self.family == "gompertz":
            rate, trend = p.get("rate", 0.0), p.get("trend", 0.0)
            if rate <= 0:
                raise ValueError("Gompertz rate must be positive")
            cumulative_hazard = rate * t if abs(trend) < 1e-10 else (
                rate * np.expm1(trend * t) / trend
            )
            result = np.exp(-cumulative_hazard)
        elif self.family == "lognormal":
            mu, sigma = p.get("mu", 0.0), p.get("sigma", 0.0)
            if sigma <= 0:
                raise ValueError("lognormal sigma must be positive")
            result = np.ones_like(t)
            positive = t > 0
            z = (np.log(t[positive]) - mu) / (sigma * sqrt(2))
            result[positive] = np.fromiter(
                (0.5 * (1.0 - erf(float(v))) for v in z), dtype=float, count=len(z)
            )
        elif self.family == "mixture_cure_weibull":
            scale, shape = p.get("scale", 0.0), p.get("shape", 0.0)
            cure = p.get("cure_fraction", -1.0)
            if scale <= 0 or shape <= 0 or not 0 <= cure < 1:
                raise ValueError("mixture-cure Weibull requires positive scale/shape and cure fraction in [0, 1)")
            susceptible = np.exp(-np.power(t / scale, shape))
            result = cure + (1.0 - cure) * susceptible
        else:
            raise ValueError(f"unsupported curve family: {self.family}")
        return np.clip(result, 0.0, 1.0)


@dataclass(frozen=True)
class CurveFit:
    curve: SurvivalCurve
    rmse: float
    n_points: int
    calibration_warning: str


@dataclass(frozen=True)
class ArmInputs:
    name: str
    os: SurvivalCurve
    pfs: SurvivalCurve
    treatment_duration: SurvivalCurve
    drug_cost_per_month: float
    administration_cost: float
    pfs_cost_per_month: float
    progressed_cost_per_month: float
    pfs_utility: float
    progressed_utility: float
    subsequent_therapy_switch_probability: float = 0.0
    subsequent_therapy_cost_per_month: float = 0.0
    adverse_event_rate_per_treatment_year: float = 0.0
    adverse_event_cost: float = 0.0
    adverse_event_disutility: float = 0.0


@dataclass(frozen=True)
class ArmResult:
    name: str
    life_years: float
    qalys: float
    total_cost: float
    pfs_years: float
    progressed_years: float
    time_on_treatment_years: float
    subsequent_therapy_years: float
    expected_adverse_events: float
    os_curve: tuple[float, ...]
    pfs_curve: tuple[float, ...]


@dataclass(frozen=True)
class PartitionedSurvivalResult:
    treatment: ArmResult
    comparator: ArmResult
    incremental_cost: float
    incremental_qaly: float
    icer: float
    incremental_nmb: float
    threshold: float
    cycles: int
    warnings: tuple[str, ...]


def _validate_km_points(times: Sequence[float], survival: Sequence[float]):
    t, s = np.asarray(times, dtype=float), np.asarray(survival, dtype=float)
    if t.ndim != 1 or s.ndim != 1 or len(t) != len(s) or len(t) < 3:
        raise ValueError("provide at least three paired time and survival points")
    if not np.isfinite(t).all() or not np.isfinite(s).all():
        raise ValueError("KM points must be finite")
    if (t <= 0).any() or (s <= 0).any() or (s > 1).any():
        raise ValueError("times must be positive and survival must be in (0, 1]")
    order = np.argsort(t)
    t, s = t[order], s[order]
    if np.any(np.diff(t) <= 0):
        raise ValueError("KM times must be unique")
    if np.any(np.diff(s) > 1e-8):
        raise ValueError("KM survival must be non-increasing")
    return t, s


def _fit_error(family: str, x: np.ndarray, times: np.ndarray,
               observed: np.ndarray) -> float:
    try:
        if family == "exponential":
            curve = SurvivalCurve(family, {"rate": exp(float(x[0]))})
        elif family == "weibull":
            curve = SurvivalCurve(family, {"scale": exp(float(x[0])),
                                           "shape": exp(float(x[1]))})
        elif family == "gompertz":
            curve = SurvivalCurve(family, {"rate": exp(float(x[0])),
                                           "trend": float(x[1])})
        else:
            curve = SurvivalCurve(family, {"mu": float(x[0]),
                                           "sigma": exp(float(x[1]))})
        residual = curve.survival(times) - observed
        return float(np.mean(residual * residual))
    except (ValueError, OverflowError, FloatingPointError):
        return float("inf")


def fit_parametric_curve(
    times: Sequence[float], survival: Sequence[float], family: str,
    *, max_iterations: int = 500,
) -> CurveFit:
    """Fit a parametric curve to digitised KM coordinates by bounded-free
    deterministic coordinate search on squared survival-probability error.

    This is not a likelihood fit: digitised KM points are correlated and their
    censoring/at-risk counts are not used. Use IPD or an appropriate published
    likelihood method for formal extrapolation.
    """
    t, s = _validate_km_points(times, survival)
    if family not in CURVE_FAMILIES:
        raise ValueError(f"family must be one of {', '.join(CURVE_FAMILIES)}")
    median_guess = max(float(np.median(t)), 0.1)
    if family == "exponential":
        x = np.array([log(max(log(2) / median_guess, 1e-4))])
    elif family == "weibull":
        x = np.array([log(median_guess), 0.0])
    elif family == "gompertz":
        x = np.array([log(max(log(2) / median_guess, 1e-4)), 0.0])
    else:
        x = np.array([log(median_guess), log(0.6)])
    step = np.full(len(x), 0.5)
    best = _fit_error(family, x, t, s)
    for _ in range(max_iterations):
        improved = False
        for j in range(len(x)):
            for direction in (-1.0, 1.0):
                candidate = x.copy()
                candidate[j] += direction * step[j]
                candidate[j] = np.clip(candidate[j], -12.0, 12.0)
                error = _fit_error(family, candidate, t, s)
                if error < best:
                    x, best, improved = candidate, error, True
        if not improved:
            step *= 0.65
        if float(np.max(step)) < 1e-5:
            break
    if not np.isfinite(best):
        raise ValueError("curve fitting did not converge to a finite solution")
    if family == "exponential":
        curve = SurvivalCurve(family, {"rate": exp(float(x[0]))})
    elif family == "weibull":
        curve = SurvivalCurve(family, {"scale": exp(float(x[0])),
                                       "shape": exp(float(x[1]))})
    elif family == "gompertz":
        curve = SurvivalCurve(family, {"rate": exp(float(x[0])),
                                       "trend": float(x[1])})
    else:
        curve = SurvivalCurve(family, {"mu": float(x[0]),
                                       "sigma": exp(float(x[1]))})
    return CurveFit(
        curve=curve, rmse=sqrt(best), n_points=len(t),
        calibration_warning=(
            "Least-squares calibration to digitised KM coordinates only; not an IPD "
            "likelihood fit. No censoring-aware standard errors or extrapolation "
            "uncertainty are estimated."
        ),
    )


def _validate_arm(arm: ArmInputs) -> None:
    if not arm.name.strip():
        raise ValueError("arm name is required")
    costs = (
        arm.drug_cost_per_month, arm.administration_cost,
        arm.pfs_cost_per_month, arm.progressed_cost_per_month,
        arm.subsequent_therapy_cost_per_month, arm.adverse_event_cost,
    )
    utilities = (arm.pfs_utility, arm.progressed_utility)
    pathway = (
        arm.subsequent_therapy_switch_probability,
        arm.adverse_event_rate_per_treatment_year,
        arm.adverse_event_disutility,
    )
    if not np.isfinite((*costs, *utilities, *pathway)).all():
        raise ValueError(f"{arm.name}: all costs, utilities and pathway inputs must be finite")
    if min(costs) < 0:
        raise ValueError(f"{arm.name}: costs cannot be negative")
    if any(value < -1.0 or value > 1.0 for value in utilities):
        raise ValueError(f"{arm.name}: health-state utilities must be between -1 and 1")
    if not 0 <= arm.subsequent_therapy_switch_probability <= 1:
        raise ValueError(f"{arm.name}: subsequent-therapy switching probability must be between 0 and 1")
    if arm.adverse_event_rate_per_treatment_year < 0:
        raise ValueError(f"{arm.name}: adverse-event rate cannot be negative")
    if not 0 <= arm.adverse_event_disutility <= 2:
        raise ValueError(f"{arm.name}: adverse-event disutility per event must be between 0 and 2")


def _evaluate_arm(arm: ArmInputs, horizon: int, cycles_per_year: int,
                  discount_cost: float, discount_qaly: float) -> ArmResult:
    _validate_arm(arm)
    times = np.arange(horizon * cycles_per_year + 1, dtype=float) / cycles_per_year
    os = arm.os.survival(times)
    pfs = arm.pfs.survival(times)
    if np.any(pfs - os > 1e-8):
        raise ValueError(f"{arm.name}: PFS survival cannot exceed OS survival at any model time")
    tot = arm.treatment_duration.survival(times)
    progressed = np.maximum(0.0, os - pfs)
    cycles = len(times) - 1
    dt = 1.0 / cycles_per_year
    pfs_mid = (pfs[:-1] + pfs[1:]) / 2.0
    prog_mid = (progressed[:-1] + progressed[1:]) / 2.0
    os_mid = (os[:-1] + os[1:]) / 2.0
    tot_mid = (tot[:-1] + tot[1:]) / 2.0
    mid_time = (np.arange(cycles, dtype=float) + 0.5) * dt
    cost_discount = 1.0 / np.power(1.0 + discount_cost, mid_time)
    qaly_discount = 1.0 / np.power(1.0 + discount_qaly, mid_time)
    life_years = float(np.sum(os_mid * dt))
    pfs_years = float(np.sum(pfs_mid * dt))
    progressed_years = float(np.sum(prog_mid * dt))
    tot_years = float(np.sum(tot_mid * dt))
    subsequent_therapy_years = float(np.sum(prog_mid * arm.subsequent_therapy_switch_probability * dt))
    expected_adverse_events = float(tot_years * arm.adverse_event_rate_per_treatment_year)
    qaly = float(np.sum(
        (pfs_mid * arm.pfs_utility + prog_mid * arm.progressed_utility)
        * dt * qaly_discount
    ) - np.sum(tot_mid * arm.adverse_event_rate_per_treatment_year
               * arm.adverse_event_disutility * dt * qaly_discount))
    costs = (
        (tot_mid * arm.drug_cost_per_month * 12.0)
        + (pfs_mid * arm.pfs_cost_per_month * 12.0)
        + (prog_mid * arm.progressed_cost_per_month * 12.0)
        + (prog_mid * arm.subsequent_therapy_switch_probability
           * arm.subsequent_therapy_cost_per_month * 12.0)
        + (tot_mid * arm.adverse_event_rate_per_treatment_year * arm.adverse_event_cost)
    ) * dt
    total_cost = float(np.sum(costs * cost_discount) + arm.administration_cost)
    return ArmResult(
        arm.name, life_years, qaly, total_cost, pfs_years, progressed_years,
        tot_years, subsequent_therapy_years, expected_adverse_events,
        tuple(float(v) for v in os), tuple(float(v) for v in pfs),
    )


def run_partitioned_survival(
    treatment: ArmInputs, comparator: ArmInputs, *, horizon_years: int = 20,
    cycles_per_year: int = 12, discount_cost: float = 0.035,
    discount_qaly: float = 0.035, threshold: float = 30000.0,
) -> PartitionedSurvivalResult:
    """Evaluate OS/PFS partitioned survival arms with half-cycle correction."""
    if treatment.name == comparator.name:
        raise ValueError("treatment and comparator names must differ")
    if isinstance(horizon_years, bool) or int(horizon_years) != horizon_years or not 1 <= horizon_years <= 60:
        raise ValueError("horizon must be an integer from 1 to 60 years")
    if isinstance(cycles_per_year, bool) or int(cycles_per_year) != cycles_per_year or not 1 <= cycles_per_year <= 52:
        raise ValueError("cycles per year must be an integer from 1 to 52")
    if not np.isfinite([discount_cost, discount_qaly, threshold]).all():
        raise ValueError("discount rates and threshold must be finite")
    if not 0 <= discount_cost < 1 or not 0 <= discount_qaly < 1 or threshold < 0:
        raise ValueError("discount rates must be in [0, 1) and threshold non-negative")
    t = _evaluate_arm(treatment, int(horizon_years), int(cycles_per_year),
                      discount_cost, discount_qaly)
    c = _evaluate_arm(comparator, int(horizon_years), int(cycles_per_year),
                      discount_cost, discount_qaly)
    delta_cost, delta_qaly = t.total_cost - c.total_cost, t.qalys - c.qalys
    icer = delta_cost / delta_qaly if delta_qaly > 0 else float("inf")
    delta_nmb = threshold * delta_qaly - delta_cost
    warnings = (
        "Parametric extrapolation beyond observed follow-up is highly uncertain; justify the family using clinical plausibility and external evidence.",
        "Post-progression switching is represented as an expected proportion of progressed occupancy receiving subsequent therapy; it does not alter OS/PFS or estimate a causal treatment-switching effect.",
        "Adverse events are represented as an expected event rate per treatment-year with per-event cost and disutility; event timing, severity mix and competing risks are not explicitly modelled.",
        "Treatment duration is modelled with a separate time-to-treatment-discontinuation curve and is not assumed equal to PFS.",
        "Utilities and costs are state-based teaching inputs; source, perspective, currency and subsequent-treatment costs must be specified for a decision submission.",
        "This deterministic engine does not propagate parameter, structural or model-selection uncertainty. Use the PSA/DSA workbench and external validation before decision use.",
    )
    return PartitionedSurvivalResult(
        t, c, delta_cost, delta_qaly, icer, delta_nmb, threshold,
        int(horizon_years) * int(cycles_per_year), warnings,
    )



@dataclass(frozen=True)
class PartitionedSurvivalPSAResult:
    incremental_cost: np.ndarray
    incremental_qaly: np.ndarray
    incremental_nmb: np.ndarray
    requested_draws: int
    accepted_draws: int
    rejected_draws: int
    seed: int

    def probability_cost_effective(self) -> float:
        return float(np.mean(self.incremental_nmb >= 0.0))

    def summary(self) -> dict[str, tuple[float, float]]:
        return {
            "incremental_cost_95": tuple(float(v) for v in np.percentile(self.incremental_cost, [2.5, 97.5])),
            "incremental_qaly_95": tuple(float(v) for v in np.percentile(self.incremental_qaly, [2.5, 97.5])),
            "incremental_nmb_95": tuple(float(v) for v in np.percentile(self.incremental_nmb, [2.5, 97.5])),
        }


def _sample_curve(curve: SurvivalCurve, cv: float, rng: np.random.Generator) -> SurvivalCurve:
    """Sample curve parameters using independent teaching distributions.

    Positive parameters use moment-matched lognormal draws. Gompertz trend and
    lognormal mu use normal draws. This deliberately does not imply a fitted
    covariance matrix or evidence-based parameter uncertainty.
    """
    sampled: dict[str, float] = {}
    for key, raw in curve.parameters.items():
        value = float(raw)
        if key == "cure_fraction":
            if not 0 <= value < 1:
                raise ValueError("mixture-cure fraction must be in [0, 1) for PSA")
            if cv == 0 or value == 0:
                sampled[key] = value
            else:
                variance = (value * cv) ** 2
                concentration = value * (1.0 - value) / max(variance, 1e-12) - 1.0
                if concentration <= 0:
                    raise ValueError("cure-fraction CV is too large for a valid beta distribution")
                sampled[key] = float(rng.beta(value * concentration, (1.0 - value) * concentration))
        elif key in {"trend", "mu"}:
            sd = max(abs(value), 0.05) * cv
            sampled[key] = float(rng.normal(value, sd))
        else:
            if value <= 0:
                raise ValueError(f"{curve.family} parameter {key} must be positive for PSA")
            variance_factor = log(1.0 + cv * cv)
            sigma = sqrt(variance_factor)
            mu = log(value) - variance_factor / 2.0
            sampled[key] = float(rng.lognormal(mu, sigma))
    return SurvivalCurve(curve.family, sampled)


def _sample_arm(arm: ArmInputs, cv: float, rng: np.random.Generator) -> ArmInputs:
    return ArmInputs(
        name=arm.name,
        os=_sample_curve(arm.os, cv, rng),
        pfs=_sample_curve(arm.pfs, cv, rng),
        treatment_duration=_sample_curve(arm.treatment_duration, cv, rng),
        drug_cost_per_month=arm.drug_cost_per_month,
        administration_cost=arm.administration_cost,
        pfs_cost_per_month=arm.pfs_cost_per_month,
        progressed_cost_per_month=arm.progressed_cost_per_month,
        pfs_utility=arm.pfs_utility,
        progressed_utility=arm.progressed_utility,
        subsequent_therapy_switch_probability=arm.subsequent_therapy_switch_probability,
        subsequent_therapy_cost_per_month=arm.subsequent_therapy_cost_per_month,
        adverse_event_rate_per_treatment_year=arm.adverse_event_rate_per_treatment_year,
        adverse_event_cost=arm.adverse_event_cost,
        adverse_event_disutility=arm.adverse_event_disutility,
    )


def run_partitioned_survival_psa(
    treatment: ArmInputs,
    comparator: ArmInputs,
    *,
    horizon_years: int = 20,
    cycles_per_year: int = 12,
    discount_cost: float = 0.035,
    discount_qaly: float = 0.035,
    threshold: float = 30000.0,
    parameter_cv: float = 0.10,
    simulations: int = 1000,
    seed: int = 2026,
) -> PartitionedSurvivalPSAResult:
    """Run parameter-only PSA around entered parametric curve coefficients.

    Costs, utilities, curve-family choice and structural assumptions remain
    fixed. Invalid draws violating PFS <= OS are rejected and reported.
    """
    if not np.isfinite(parameter_cv) or not 0 <= parameter_cv <= 0.75:
        raise ValueError("parameter CV must be between 0 and 0.75")
    if isinstance(simulations, bool) or int(simulations) != simulations or not 100 <= simulations <= 5000:
        raise ValueError("simulations must be an integer from 100 to 5,000")
    if isinstance(seed, bool) or int(seed) != seed or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer from 0 to 4,294,967,295")
    # Validate the deterministic inputs before starting the simulation.
    run_partitioned_survival(
        treatment, comparator, horizon_years=horizon_years,
        cycles_per_year=cycles_per_year, discount_cost=discount_cost,
        discount_qaly=discount_qaly, threshold=threshold,
    )
    rng = np.random.default_rng(int(seed))
    costs: list[float] = []
    qalys: list[float] = []
    nmbs: list[float] = []
    attempts = 0
    max_attempts = int(simulations) * 20
    while len(costs) < simulations and attempts < max_attempts:
        attempts += 1
        sampled_t = _sample_arm(treatment, parameter_cv, rng)
        sampled_c = _sample_arm(comparator, parameter_cv, rng)
        try:
            result = run_partitioned_survival(
                sampled_t, sampled_c, horizon_years=horizon_years,
                cycles_per_year=cycles_per_year, discount_cost=discount_cost,
                discount_qaly=discount_qaly, threshold=threshold,
            )
        except ValueError as exc:
            if "PFS survival cannot exceed OS survival" in str(exc):
                continue
            raise
        costs.append(result.incremental_cost)
        qalys.append(result.incremental_qaly)
        nmbs.append(result.incremental_nmb)
    if len(costs) != simulations:
        raise ValueError(
            f"Only {len(costs)} valid PSA draws were obtained after {attempts} attempts; "
            "review curve parameters and reduce parameter CV."
        )
    return PartitionedSurvivalPSAResult(
        np.asarray(costs), np.asarray(qalys), np.asarray(nmbs),
        int(simulations), len(costs), attempts - len(costs), int(seed),
    )
