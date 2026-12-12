"""Explicit scenario-weighted structural uncertainty for oncology PSMs.

Scenario weights are user-specified judgement inputs, not probabilities inferred
from fit statistics. Every scenario is re-run through the same economic model.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np

from ma.partitioned_survival import ArmInputs, SurvivalCurve, run_partitioned_survival


@dataclass(frozen=True)
class StructuralScenarioResult:
    label: str
    weight: float
    incremental_cost: float
    incremental_qaly: float
    incremental_nmb: float
    icer: float


@dataclass(frozen=True)
class StructuralUncertaintyResult:
    scenarios: tuple[StructuralScenarioResult, ...]
    normalized_weights: tuple[float, ...]
    expected_incremental_cost: float
    expected_incremental_qaly: float
    expected_incremental_nmb: float
    probability_cost_effective: float
    incremental_nmb_interval: tuple[float, float]


def _curve(value: Mapping[str, object], label: str) -> SurvivalCurve:
    if not isinstance(value, Mapping) or set(value) != {"family", "parameters"}:
        raise ValueError(f"{label} must contain exactly family and parameters")
    family = value["family"]
    params = value["parameters"]
    if not isinstance(family, str) or not isinstance(params, Mapping):
        raise ValueError(f"{label} family and parameters have invalid types")
    return SurvivalCurve(family, {str(k): float(v) for k, v in params.items()})


def run_structural_uncertainty(
    treatment: ArmInputs,
    comparator: ArmInputs,
    scenarios: Sequence[Mapping[str, object]],
    *,
    horizon_years: int = 20,
    cycles_per_year: int = 12,
    discount_cost: float = 0.035,
    discount_qaly: float = 0.035,
    threshold: float = 30000.0,
) -> StructuralUncertaintyResult:
    """Evaluate explicit OS/PFS curve-family scenarios with declared weights.

    Each scenario supplies label, non-negative weight, and four curve objects:
    treatment_os, treatment_pfs, comparator_os, comparator_pfs. ToT, costs and
    utilities remain those of the base arms. Weights are normalised to sum to 1.
    """
    if not isinstance(scenarios, Sequence) or isinstance(scenarios, (str, bytes)):
        raise ValueError("scenarios must be a sequence")
    if not 1 <= len(scenarios) <= 100:
        raise ValueError("provide between 1 and 100 structural scenarios")
    required = {
        "label", "weight", "treatment_os", "treatment_pfs",
        "comparator_os", "comparator_pfs",
    }
    weights: list[float] = []
    results: list[StructuralScenarioResult] = []
    for index, scenario in enumerate(scenarios):
        if (not isinstance(scenario, Mapping)
                or set(scenario) not in (required, required | {"parameter_covariance"})):
            raise ValueError(f"scenario {index + 1} must contain required curve fields and optional parameter_covariance")
        label = scenario["label"]
        weight = float(scenario["weight"])
        if not isinstance(label, str) or not label.strip() or len(label) > 100:
            raise ValueError(f"scenario {index + 1} needs a label of 1–100 characters")
        if not np.isfinite(weight) or weight < 0:
            raise ValueError(f"scenario {label}: weight must be finite and non-negative")
        tx = ArmInputs(
            **{**treatment.__dict__,
               "os": _curve(scenario["treatment_os"], f"{label} treatment_os"),
               "pfs": _curve(scenario["treatment_pfs"], f"{label} treatment_pfs")}
        )
        ctrl = ArmInputs(
            **{**comparator.__dict__,
               "os": _curve(scenario["comparator_os"], f"{label} comparator_os"),
               "pfs": _curve(scenario["comparator_pfs"], f"{label} comparator_pfs")}
        )
        model = run_partitioned_survival(
            tx, ctrl, horizon_years=horizon_years, cycles_per_year=cycles_per_year,
            discount_cost=discount_cost, discount_qaly=discount_qaly, threshold=threshold,
        )
        weights.append(weight)
        results.append(StructuralScenarioResult(
            label, weight, model.incremental_cost, model.incremental_qaly,
            model.incremental_nmb, model.icer,
        ))
    weight_array = np.asarray(weights, dtype=float)
    if not np.isfinite(weight_array).all() or float(weight_array.sum()) <= 0:
        raise ValueError("at least one scenario weight must be positive")
    normalised = weight_array / weight_array.sum()
    costs = np.asarray([r.incremental_cost for r in results])
    qalys = np.asarray([r.incremental_qaly for r in results])
    nmb = np.asarray([r.incremental_nmb for r in results])
    order = np.argsort(nmb)
    sorted_nmb, sorted_weights = nmb[order], normalised[order]
    cumulative = np.cumsum(sorted_weights)
    low = float(sorted_nmb[min(int(np.searchsorted(cumulative, 0.025)), len(sorted_nmb) - 1)])
    high = float(sorted_nmb[min(int(np.searchsorted(cumulative, 0.975)), len(sorted_nmb) - 1)])
    return StructuralUncertaintyResult(
        tuple(results), tuple(float(v) for v in normalised),
        float(np.dot(normalised, costs)), float(np.dot(normalised, qalys)),
        float(np.dot(normalised, nmb)),
        float(np.dot(normalised, (nmb >= 0).astype(float))),
        (low, high),
    )
