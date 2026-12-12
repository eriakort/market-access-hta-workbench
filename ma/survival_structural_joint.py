"""Nested parameter and structural uncertainty for oncology PSMs.

Outer scenario weights are explicit expert judgements. Within each scenario,
log-parameter draws use supplied observed-information covariance matrices.
Covariance is independent between curve components unless externally modelled.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np

from ma.partitioned_survival import ArmInputs, SurvivalCurve, run_partitioned_survival


CURVES = ("treatment_os", "treatment_pfs", "comparator_os", "comparator_pfs")


@dataclass(frozen=True)
class JointScenarioSummary:
    label: str
    weight: float
    accepted_draws: int
    rejected_draws: int
    mean_incremental_cost: float
    mean_incremental_qaly: float
    mean_incremental_nmb: float
    probability_cost_effective: float


@dataclass(frozen=True)
class JointUncertaintyResult:
    scenarios: tuple[JointScenarioSummary, ...]
    normalized_weights: tuple[float, ...]
    expected_incremental_cost: float
    expected_incremental_qaly: float
    expected_incremental_nmb: float
    probability_cost_effective: float
    incremental_nmb_interval: tuple[float, float]
    total_accepted_draws: int
    total_rejected_draws: int


def _curve_spec(value: Mapping[str, object], label: str):
    if not isinstance(value, Mapping) or set(value) != {"family", "parameters"}:
        raise ValueError(f"{label} must contain exactly family and parameters")
    family, params = value["family"], value["parameters"]
    if not isinstance(family, str) or not isinstance(params, Mapping):
        raise ValueError(f"{label} family and parameters have invalid types")
    curve = SurvivalCurve(family, {str(k): float(v) for k, v in params.items()})
    return curve


def _covariance(value, family, label):
    if value is None:
        return None
    names = ("rate",) if family == "exponential" else (
        ("scale", "shape") if family == "weibull" else None
    )
    if names is None:
        raise ValueError(f"{label}: covariance draws support exponential and Weibull curves only")
    matrix = np.asarray(value, dtype=float)
    if matrix.shape != (len(names), len(names)) or not np.isfinite(matrix).all():
        raise ValueError(f"{label}: covariance must be a finite {len(names)}x{len(names)} matrix")
    if not np.allclose(matrix, matrix.T, atol=1e-10):
        raise ValueError(f"{label}: covariance must be symmetric")
    if np.min(np.linalg.eigvalsh(matrix)) <= 0:
        raise ValueError(f"{label}: covariance must be positive definite")
    return matrix, names


def _draw_curve(spec, covariance, rng, label):
    curve = _curve_spec(spec, label)
    if covariance is None:
        return curve
    matrix, names = _covariance(covariance, curve.family, label)
    if set(curve.parameters) != set(names):
        raise ValueError(f"{label}: parameter names must be {names}")
    mean = np.log([curve.parameters[name] for name in names])
    sampled = rng.multivariate_normal(mean, matrix, check_valid="raise")
    return SurvivalCurve(curve.family, dict(zip(names, np.exp(sampled))))


def _weighted_quantile(values, weights, probability):
    order = np.argsort(values)
    sorted_values, sorted_weights = values[order], weights[order]
    cumulative = np.cumsum(sorted_weights) / np.sum(sorted_weights)
    return float(sorted_values[min(int(np.searchsorted(cumulative, probability)), len(values) - 1)])


def run_joint_survival_uncertainty(
    treatment: ArmInputs,
    comparator: ArmInputs,
    scenarios: Sequence[Mapping[str, object]],
    *,
    draws_per_scenario: int = 500,
    seed: int = 2026,
    horizon_years: int = 20,
    cycles_per_year: int = 12,
    discount_cost: float = 0.035,
    discount_qaly: float = 0.035,
    threshold: float = 30000.0,
    max_attempt_multiplier: int = 20,
) -> JointUncertaintyResult:
    """Combine declared structural weights with within-scenario parameter draws.

    Each scenario uses the same schema as run_structural_uncertainty and may add
    parameter_covariance: a map from curve key to covariance matrix on log
    parameters. Missing matrices hold that curve fixed. Covariance between
    separate curves and non-survival inputs is not represented.
    """
    if not isinstance(scenarios, Sequence) or isinstance(scenarios, (str, bytes)):
        raise ValueError("scenarios must be a sequence")
    if not 1 <= len(scenarios) <= 100:
        raise ValueError("provide between 1 and 100 scenarios")
    if isinstance(draws_per_scenario, bool) or int(draws_per_scenario) != draws_per_scenario or not 100 <= draws_per_scenario <= 5000:
        raise ValueError("draws_per_scenario must be an integer from 100 to 5,000")
    if isinstance(seed, bool) or int(seed) != seed or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer from 0 to 4,294,967,295")
    required = {"label", "weight", *CURVES}
    parsed, weights = [], []
    for index, scenario in enumerate(scenarios):
        if not isinstance(scenario, Mapping) or set(scenario) - (required | {"parameter_covariance"}) or not required.issubset(scenario):
            raise ValueError(f"scenario {index + 1} has missing or unknown fields")
        label = scenario["label"]
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise ValueError(f"scenario {index + 1} needs a label of 1–100 characters")
        weight = float(scenario["weight"])
        if not np.isfinite(weight) or weight < 0:
            raise ValueError(f"{label}: weight must be finite and non-negative")
        covariance = scenario.get("parameter_covariance", {})
        if not isinstance(covariance, Mapping) or set(covariance) - set(CURVES):
            raise ValueError(f"{label}: parameter_covariance must map known curve keys to matrices")
        curves = {key: _curve_spec(scenario[key], f"{label} {key}") for key in CURVES}
        matrices = {
            key: _covariance(covariance[key], curves[key].family, f"{label} {key}")
            for key in covariance
        }
        parsed.append((label, weight, scenario, matrices))
        weights.append(weight)
    weights = np.asarray(weights, dtype=float)
    if not np.isfinite(weights).all() or weights.sum() <= 0:
        raise ValueError("at least one scenario weight must be positive")
    weights /= weights.sum()

    rng = np.random.default_rng(int(seed))
    all_cost, all_qaly, all_nmb, all_weights = [], [], [], []
    summaries = []
    total_rejected = 0
    for (label, _, scenario, matrices), outer_weight in zip(parsed, weights):
        costs, qalys, nmbs = [], [], []
        rejected = 0
        attempts = 0
        while len(costs) < int(draws_per_scenario) and attempts < int(draws_per_scenario) * int(max_attempt_multiplier):
            attempts += 1
            sampled = {}
            for key in CURVES:
                covariance = matrices.get(key)
                sampled[key] = _draw_curve(
                    scenario[key], covariance, rng, f"{label} {key}"
                )
            tx = ArmInputs(**{**treatment.__dict__, "os": sampled["treatment_os"], "pfs": sampled["treatment_pfs"]})
            ctrl = ArmInputs(**{**comparator.__dict__, "os": sampled["comparator_os"], "pfs": sampled["comparator_pfs"]})
            try:
                result = run_partitioned_survival(
                    tx, ctrl, horizon_years=horizon_years, cycles_per_year=cycles_per_year,
                    discount_cost=discount_cost, discount_qaly=discount_qaly, threshold=threshold,
                )
            except ValueError as exc:
                if "PFS survival cannot exceed OS" in str(exc):
                    rejected += 1
                    continue
                raise
            costs.append(result.incremental_cost)
            qalys.append(result.incremental_qaly)
            nmbs.append(result.incremental_nmb)
        if len(costs) != int(draws_per_scenario):
            raise ValueError(
                f"{label}: only {len(costs)} valid draws after {attempts} attempts; "
                "review curve means/covariances and PFS ≤ OS coherence"
            )
        cost_array, qaly_array, nmb_array = map(np.asarray, (costs, qalys, nmbs))
        summaries.append(JointScenarioSummary(
            label, float(outer_weight), len(costs), rejected,
            float(cost_array.mean()), float(qaly_array.mean()), float(nmb_array.mean()),
            float(np.mean(nmb_array >= 0)),
        ))
        all_cost.extend(costs)
        all_qaly.extend(qalys)
        all_nmb.extend(nmbs)
        all_weights.extend([float(outer_weight) / len(costs)] * len(costs))
        total_rejected += rejected
    cost_values, qaly_values, nmb_values = map(np.asarray, (all_cost, all_qaly, all_nmb))
    draw_weights = np.asarray(all_weights)
    return JointUncertaintyResult(
        tuple(summaries), tuple(float(w) for w in weights),
        float(np.dot(draw_weights, cost_values)),
        float(np.dot(draw_weights, qaly_values)),
        float(np.dot(draw_weights, nmb_values)),
        float(np.dot(draw_weights, (nmb_values >= 0).astype(float))),
        (_weighted_quantile(nmb_values, draw_weights, 0.025),
         _weighted_quantile(nmb_values, draw_weights, 0.975)),
        len(all_nmb), total_rejected,
    )
