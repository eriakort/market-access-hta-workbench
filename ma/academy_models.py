"""Validated teaching engines for core health-economic models.

All functions are deterministic unless a random seed is explicitly supplied.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable
import numpy as np


class ModelInputError(ValueError):
    """Raised when a model input violates its mathematical contract."""


def _probability(value: float, name: str) -> float:
    value = float(value)
    if not np.isfinite(value) or value < 0 or value > 1:
        raise ModelInputError(f"{name} must be a finite probability between 0 and 1.")
    return value


def diagnostic_strategy(prevalence: float, sensitivity: float, specificity: float,
                        test_cost: float, treatment_cost: float,
                        treatment_qaly_gain: float,
                        false_positive_qaly_loss: float = 0.0) -> dict:
    """Expected outcomes per person for a test-and-treat strategy."""
    p = _probability(prevalence, "prevalence")
    se = _probability(sensitivity, "sensitivity")
    sp = _probability(specificity, "specificity")
    quantities = np.asarray([test_cost, treatment_cost, treatment_qaly_gain, false_positive_qaly_loss], dtype=float)
    if not np.all(np.isfinite(quantities)) or np.any(quantities < 0):
        raise ModelInputError("Costs, QALY gain and false-positive QALY loss must be finite and non-negative.")
    branches = {
        "true_positive": p * se,
        "false_negative": p * (1 - se),
        "false_positive": (1 - p) * (1 - sp),
        "true_negative": (1 - p) * sp,
    }
    treated = branches["true_positive"] + branches["false_positive"]
    return {
        "branches": branches,
        "expected_treated": treated,
        "expected_cost": float(test_cost + treated * treatment_cost),
        "expected_qaly_gain": float(branches["true_positive"] * treatment_qaly_gain
                                    - branches["false_positive"] * false_positive_qaly_loss),
        "test_positive_probability": treated,
    }


def compare_diagnostic_strategies(test_strategy: dict, comparator_strategy: dict) -> dict:
    """Calculate incremental outcomes; do not infer CE from an ICER threshold."""
    dc = test_strategy["expected_cost"] - comparator_strategy["expected_cost"]
    dq = test_strategy["expected_qaly_gain"] - comparator_strategy["expected_qaly_gain"]
    return {"incremental_cost": float(dc), "incremental_qaly": float(dq),
            "icer": float(dc / dq) if dq > 0 else None,
            "dominant": bool(dc < 0 and dq > 0), "dominated": bool(dc > 0 and dq < 0)}


@dataclass(frozen=True)
class MarkovResult:
    trace: np.ndarray
    cycle_costs: np.ndarray
    cycle_qalys: np.ndarray
    total_cost: float
    total_qalys: float


def validate_transition_matrix(transition: Iterable[Iterable[float]],
                               absorbing_states: Iterable[int] = (),
                               tolerance: float = 1e-8) -> np.ndarray:
    """Validate (never silently renormalise) a row-stochastic transition matrix."""
    matrix = np.asarray(transition, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] == 0:
        raise ModelInputError("Transition matrix must be a non-empty square matrix.")
    if not np.all(np.isfinite(matrix)):
        raise ModelInputError("Transition probabilities must all be finite.")
    if np.any(matrix < 0) or np.any(matrix > 1):
        raise ModelInputError("Transition probabilities must be between 0 and 1.")
    row_sums = matrix.sum(axis=1)
    bad = np.where(np.abs(row_sums - 1.0) > tolerance)[0]
    if len(bad):
        detail = ", ".join(f"row {i} sums to {row_sums[i]:.6g}" for i in bad)
        raise ModelInputError(f"Every transition row must sum to 1; {detail}.")
    for index in absorbing_states:
        if index < 0 or index >= len(matrix):
            raise ModelInputError(f"Absorbing-state index {index} is out of range.")
        expected = np.zeros(len(matrix))
        expected[index] = 1.0
        if not np.allclose(matrix[index], expected, atol=tolerance, rtol=0):
            raise ModelInputError(f"State {index} is declared absorbing but its row is not self-transition only.")
    return matrix


def run_cohort_markov(transition: Iterable[Iterable[float]], utilities: Iterable[float],
                      costs: Iterable[float], cycles: int, discount_cost: float = 0.035,
                      discount_qaly: float = 0.035, initial_state: Iterable[float] | None = None,
                      absorbing_states: Iterable[int] = (),
                      half_cycle_correction: bool = True) -> MarkovResult:
    """Run cohort Markov with optional HCC and cycle-midpoint discounting."""
    matrix = validate_transition_matrix(transition, absorbing_states)
    n = matrix.shape[0]
    utility, cost = np.asarray(utilities, dtype=float), np.asarray(costs, dtype=float)
    if utility.shape != (n,) or cost.shape != (n,):
        raise ModelInputError("Utilities and costs must have one value per Markov state.")
    if not np.all(np.isfinite(utility)) or np.any(utility < 0) or np.any(utility > 1):
        raise ModelInputError("State utilities must be finite values between 0 and 1.")
    if not np.all(np.isfinite(cost)) or np.any(cost < 0):
        raise ModelInputError("State costs must be finite and non-negative.")
    if not isinstance(cycles, int) or cycles < 1:
        raise ModelInputError("cycles must be a positive integer.")
    if not (np.isfinite(discount_cost) and 0 <= discount_cost < 1):
        raise ModelInputError("Cost discount rate must be between 0 and 1.")
    if not (np.isfinite(discount_qaly) and 0 <= discount_qaly < 1):
        raise ModelInputError("QALY discount rate must be between 0 and 1.")
    state = np.zeros(n) if initial_state is None else np.asarray(initial_state, dtype=float)
    if initial_state is None:
        state[0] = 1.0
    if state.shape != (n,) or not np.all(np.isfinite(state)) or np.any(state < 0):
        raise ModelInputError("Initial cohort must contain finite non-negative state proportions.")
    if not np.isclose(state.sum(), 1.0, atol=1e-8):
        raise ModelInputError("Initial cohort proportions must sum to 1.")
    trace, cycle_costs, cycle_qalys = [state.copy()], [], []
    for cycle in range(cycles):
        next_state = state @ matrix
        occupancy = (state + next_state) / 2 if half_cycle_correction else state
        time = cycle + (0.5 if half_cycle_correction else 0.0)
        cycle_costs.append(float(occupancy @ cost / ((1 + discount_cost) ** time)))
        cycle_qalys.append(float(occupancy @ utility / ((1 + discount_qaly) ** time)))
        if np.any(next_state < -1e-10) or not np.isclose(next_state.sum(), 1.0, atol=1e-8):
            raise ModelInputError("Cohort trace failed non-negativity or conservation checks.")
        state = next_state
        trace.append(state.copy())
    cc, cq = np.asarray(cycle_costs), np.asarray(cycle_qalys)
    return MarkovResult(np.asarray(trace), cc, cq, float(cc.sum()), float(cq.sum()))


def compare_markov_strategies(intervention: MarkovResult, comparator: MarkovResult,
                              wtp_threshold: float) -> dict:
    if not np.isfinite(wtp_threshold) or wtp_threshold < 0:
        raise ModelInputError("Willingness-to-pay threshold must be finite and non-negative.")
    dc, dq = intervention.total_cost - comparator.total_cost, intervention.total_qalys - comparator.total_qalys
    return {"incremental_cost": dc, "incremental_qaly": dq,
            "icer": dc / dq if abs(dq) > 1e-12 else None,
            "incremental_nmb": wtp_threshold * dq - dc,
            "intervention_dominant": dc < 0 and dq > 0,
            "intervention_dominated": dc > 0 and dq < 0}


def markov_psa(transition_a: Iterable[Iterable[float]], transition_b: Iterable[Iterable[float]],
               utilities_a: Iterable[float], utilities_b: Iterable[float],
               costs_a: Iterable[float], costs_b: Iterable[float], cycles: int,
               thresholds: Iterable[float], iterations: int = 1000, seed: int = 2026,
               concentration: float = 200.0) -> dict:
    """Sample transition rows from Dirichlet distributions and recalculate both arms.

    The concentration is an illustrative teaching prior, not an evidence-derived SE.
    Costs and utilities are fixed in this first PSA exercise.
    """
    if iterations < 1 or concentration <= 0:
        raise ModelInputError("PSA iterations and Dirichlet concentration must be positive.")
    base_a = validate_transition_matrix(transition_a, absorbing_states=[2])
    base_b = validate_transition_matrix(transition_b, absorbing_states=[2])
    if base_a.shape != base_b.shape or base_a.shape[0] != 3:
        raise ModelInputError("Starter PSA currently expects two 3-state strategies.")
    rng, delta_cost, delta_qaly = np.random.default_rng(seed), [], []
    for _ in range(iterations):
        sampled = []
        for base in (base_a, base_b):
            draw = base.copy()
            for row in range(2):
                draw[row] = rng.dirichlet(np.maximum(base[row] * concentration, 1e-6))
            sampled.append(draw)
        a = run_cohort_markov(sampled[0], utilities_a, costs_a, cycles, absorbing_states=[2])
        b = run_cohort_markov(sampled[1], utilities_b, costs_b, cycles, absorbing_states=[2])
        delta_cost.append(a.total_cost - b.total_cost)
        delta_qaly.append(a.total_qalys - b.total_qalys)
    dc, dq = np.asarray(delta_cost), np.asarray(delta_qaly)
    ts = np.asarray(list(thresholds), dtype=float)
    if np.any(~np.isfinite(ts)) or np.any(ts < 0):
        raise ModelInputError("PSA thresholds must be finite and non-negative.")
    inmb = ts[:, None] * dq[None, :] - dc[None, :]
    ceac = np.mean(inmb > 0, axis=1)
    return {"incremental_cost": dc, "incremental_qaly": dq, "thresholds": ts,
            "ceac": ceac, "probability_cost_effective": ceac, "incremental_nmb": inmb}
