"""Continuous-time multi-state cohort model for HEOR decision analysis.

Transition intensities are supplied as a generator matrix Q (per year). The
matrix exponential is evaluated by uniformization, avoiding a SciPy runtime
dependency. State rewards use the trapezoidal/half-cycle occupancy convention.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class MultiStateResult:
    states: tuple[str, ...]
    times_years: np.ndarray
    occupancy: np.ndarray
    transition_probabilities: np.ndarray
    state_years: np.ndarray
    discounted_cost: float
    discounted_qalys: float
    undiscounted_cost: float
    undiscounted_qalys: float
    transition_cost: float
    warnings: tuple[str, ...]


def _validate_generator(generator: np.ndarray, n: int) -> np.ndarray:
    q = np.asarray(generator, dtype=float)
    if q.shape != (n, n) or not np.all(np.isfinite(q)):
        raise ValueError("Generator matrix must be finite and have one row and column per state.")
    off = q.copy()
    np.fill_diagonal(off, 0.0)
    if np.any(off < 0):
        raise ValueError("Off-diagonal transition intensities must be non-negative.")
    if np.any(np.diag(q) > 1e-12):
        raise ValueError("Generator diagonal entries must be zero or negative.")
    if not np.allclose(q.sum(axis=1), 0.0, atol=1e-9, rtol=0):
        raise ValueError("Each generator row must sum to zero; diagonal entries equal negative total exit intensity.")
    return q


def _uniformized_exponential(q: np.ndarray, duration: float) -> np.ndarray:
    """Return exp(Q * duration) using stable uniformization and sub-stepping."""
    if duration < 0 or not math.isfinite(duration):
        raise ValueError("Transition duration must be finite and non-negative.")
    n = q.shape[0]
    if duration == 0:
        return np.eye(n)
    rate = float(np.max(-np.diag(q)))
    if rate <= 1e-15:
        return np.eye(n)
    # Keep each Poisson mean moderate to avoid underflow and excessive summation.
    pieces = max(1, int(math.ceil(rate * duration / 20.0)))
    dt = duration / pieces
    p = np.eye(n) + q / rate
    if np.min(p) < -1e-10:
        raise ValueError("Generator matrix produced an invalid uniformization transition matrix.")
    p = np.maximum(p, 0.0)
    p /= p.sum(axis=1, keepdims=True)
    mean = rate * dt
    weight = math.exp(-mean)
    term = np.eye(n)
    result = weight * term
    cumulative = weight
    k = 0
    while 1.0 - cumulative > 1e-14:
        k += 1
        term = term @ p
        weight *= mean / k
        result += weight * term
        cumulative += weight
        if k > 1000:
            raise ArithmeticError("Uniformization did not converge within 1,000 terms.")
    result = np.maximum(result, 0.0)
    result /= result.sum(axis=1, keepdims=True)
    for _ in range(pieces - 1):
        result = result @ _single_step_exponential(q, dt)
    return result


def _single_step_exponential(q: np.ndarray, duration: float) -> np.ndarray:
    n = q.shape[0]
    rate = float(np.max(-np.diag(q)))
    if rate <= 1e-15:
        return np.eye(n)
    p = np.eye(n) + q / rate
    p = np.maximum(p, 0.0)
    p /= p.sum(axis=1, keepdims=True)
    mean = rate * duration
    weight = math.exp(-mean)
    term = np.eye(n)
    result = weight * term
    cumulative = weight
    k = 0
    while 1.0 - cumulative > 1e-14:
        k += 1
        term = term @ p
        weight *= mean / k
        result += weight * term
        cumulative += weight
        if k > 1000:
            raise ArithmeticError("Uniformization did not converge within 1,000 terms.")
    result = np.maximum(result, 0.0)
    return result / result.sum(axis=1, keepdims=True)


def run_multistate_model(
    states,
    generator,
    initial_distribution,
    state_costs,
    state_utilities,
    *,
    transition_costs=None,
    horizon_years=10.0,
    cycle_years=1.0 / 12.0,
    cost_discount_rate=0.035,
    utility_discount_rate=0.035,
) -> MultiStateResult:
    """Run a continuous-time multi-state cohort model with state and transition rewards.

    Costs are per person-year in each state; transition costs are one-off per
    transition. Utilities are state utility weights on the 0–1 scale.
    """
    names = tuple(str(s).strip() for s in states)
    n = len(names)
    if n < 2 or any(not s for s in names) or len(set(names)) != n:
        raise ValueError("Provide at least two unique, non-empty state names.")
    q = _validate_generator(generator, n)
    initial = np.asarray(initial_distribution, dtype=float)
    costs = np.asarray(state_costs, dtype=float)
    utilities = np.asarray(state_utilities, dtype=float)
    if initial.shape != (n,) or not np.all(np.isfinite(initial)) or np.any(initial < 0):
        raise ValueError("Initial distribution must contain finite non-negative shares for every state.")
    if not math.isclose(float(initial.sum()), 1.0, abs_tol=1e-9):
        raise ValueError("Initial state shares must sum to 1.")
    if costs.shape != (n,) or not np.all(np.isfinite(costs)) or np.any(costs < 0):
        raise ValueError("State costs must be finite non-negative annual amounts.")
    if utilities.shape != (n,) or not np.all(np.isfinite(utilities)) or np.any((utilities < 0) | (utilities > 1)):
        raise ValueError("State utilities must be finite and between 0 and 1.")
    tc = np.zeros((n, n)) if transition_costs is None else np.asarray(transition_costs, dtype=float)
    if tc.shape != (n, n) or not np.all(np.isfinite(tc)) or np.any(tc < 0):
        raise ValueError("Transition costs must be a finite non-negative square matrix.")
    if np.any(np.diag(tc) != 0):
        raise ValueError("Diagonal transition costs must be zero.")
    for value, label in ((horizon_years, "horizon"), (cycle_years, "cycle length")):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{label.capitalize()} must be finite and positive.")
    if cycle_years > 1:
        raise ValueError("Cycle length must not exceed one year.")
    for value, label in ((cost_discount_rate, "cost"), (utility_discount_rate, "utility")):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{label.capitalize()} discount rate must be finite and non-negative.")
    cycles = int(math.ceil(horizon_years / cycle_years))
    dt = min(cycle_years, horizon_years / cycles)
    times = np.linspace(0.0, cycles * dt, cycles + 1)
    transition = _uniformized_exponential(q, dt)
    if np.any(transition < -1e-10) or not np.allclose(transition.sum(axis=1), 1.0, atol=1e-9):
        raise ArithmeticError("Transition matrix failed probability-conservation checks.")

    occupancy = np.zeros((cycles + 1, n))
    occupancy[0] = initial
    state_years = np.zeros(n)
    undiscounted_state_cost = 0.0
    undiscounted_qalys = 0.0
    discounted_state_cost = 0.0
    discounted_qalys = 0.0
    transition_cost_total = 0.0
    discounted_transition_cost = 0.0
    for c in range(cycles):
        start = occupancy[c]
        end = start @ transition
        occupancy[c + 1] = end
        average = (start + end) / 2.0
        state_years += average * dt
        midpoint = (times[c] + times[c + 1]) / 2.0
        cost_factor = (1.0 + cost_discount_rate) ** (-midpoint)
        qaly_factor = (1.0 + utility_discount_rate) ** (-midpoint)
        period_cost = float(average @ costs) * dt
        period_qaly = float(average @ utilities) * dt
        flow = start[:, None] * transition
        np.fill_diagonal(flow, 0.0)
        period_transition_cost = float(np.sum(flow * tc))
        undiscounted_state_cost += period_cost
        undiscounted_qalys += period_qaly
        discounted_state_cost += period_cost * cost_factor
        discounted_qalys += period_qaly * qaly_factor
        transition_cost_total += period_transition_cost
        discounted_transition_cost += period_transition_cost * cost_factor
    total_cost = discounted_state_cost + discounted_transition_cost
    warnings = (
        "Transition intensities are assumed constant within each cycle and over the model horizon.",
        "The half-cycle convention uses average start/end state occupancy; transition costs are applied to expected end-of-cycle flows.",
        "This is a cohort model, not an individual-level simulation; heterogeneity and history-dependent tunnel states must be represented explicitly.",
        "The model does not estimate transition intensities from patient-level data or propagate parameter uncertainty.",
    )
    return MultiStateResult(
        states=names, times_years=times, occupancy=occupancy,
        transition_probabilities=transition, state_years=state_years,
        discounted_cost=total_cost, discounted_qalys=discounted_qalys,
        undiscounted_cost=undiscounted_state_cost + transition_cost_total,
        undiscounted_qalys=undiscounted_qalys,
        transition_cost=transition_cost_total, warnings=warnings,
    )



@dataclass(frozen=True)
class MultiStatePSAResult:
    incremental_cost: np.ndarray
    incremental_qalys: np.ndarray
    incremental_nmb: np.ndarray
    probability_cost_effective: float
    cost_interval: tuple[float, float]
    qaly_interval: tuple[float, float]
    nmb_interval: tuple[float, float]
    treatment_cost: np.ndarray
    comparator_cost: np.ndarray
    treatment_qalys: np.ndarray
    comparator_qalys: np.ndarray
    simulations: int
    seed: int
    willingness_to_pay: float


def _sample_generator(rng, generator, coefficient_of_variation):
    """Sample positive off-diagonal intensities from moment-matched lognormals."""
    q = np.asarray(generator, dtype=float)
    cv = np.asarray(coefficient_of_variation, dtype=float)
    n = q.shape[0]
    if cv.shape != (n, n) or not np.all(np.isfinite(cv)) or np.any(cv < 0):
        raise ValueError("Transition-intensity CV matrix must be finite, non-negative and match the generator.")
    if np.any(np.diag(cv) != 0):
        raise ValueError("Transition-intensity CV matrix diagonal must be zero.")
    sampled = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            mean = q[i, j]
            variation = cv[i, j]
            if mean <= 0:
                if variation != 0:
                    raise ValueError("Structural-zero transition intensities must have zero CV.")
                sampled[i, j] = 0.0
            elif variation == 0:
                sampled[i, j] = mean
            else:
                sigma2 = math.log1p(variation ** 2)
                sampled[i, j] = rng.lognormal(math.log(mean) - sigma2 / 2.0, math.sqrt(sigma2))
        sampled[i, i] = -float(np.sum(sampled[i]))
    return sampled


def run_multistate_psa(
    states,
    treatment_generator,
    comparator_generator,
    initial_distribution,
    state_costs,
    state_utilities,
    treatment_transition_costs=None,
    comparator_transition_costs=None,
    *,
    treatment_intensity_cv=None,
    comparator_intensity_cv=None,
    horizon_years=10.0,
    cycle_years=1.0 / 12.0,
    cost_discount_rate=0.035,
    utility_discount_rate=0.035,
    willingness_to_pay=30000.0,
    simulations=1000,
    seed=2026,
) -> MultiStatePSAResult:
    """Compare two multi-state strategies with PSA on transition intensities.

    Each positive off-diagonal intensity is sampled independently from a
    moment-matched lognormal distribution. Structural-zero transitions remain
    zero; row diagonals are recalculated to preserve valid generator matrices.
    State rewards and transition costs are held fixed in this PSA.
    """
    names = tuple(str(s).strip() for s in states)
    n = len(names)
    tq = _validate_generator(treatment_generator, n)
    cq = _validate_generator(comparator_generator, n)
    tcv = np.zeros((n, n)) if treatment_intensity_cv is None else np.asarray(treatment_intensity_cv, dtype=float)
    ccv = np.zeros((n, n)) if comparator_intensity_cv is None else np.asarray(comparator_intensity_cv, dtype=float)
    # Validate CV matrices before starting a potentially expensive simulation.
    _sample_generator(np.random.default_rng(seed), tq, tcv)
    _sample_generator(np.random.default_rng(seed + 1), cq, ccv)
    if not isinstance(simulations, (int, np.integer)) or isinstance(simulations, bool) or not 100 <= simulations <= 10000:
        raise ValueError("PSA simulations must be an integer between 100 and 10,000.")
    if not math.isfinite(willingness_to_pay) or willingness_to_pay < 0:
        raise ValueError("Willingness-to-pay must be finite and non-negative.")
    rng = np.random.default_rng(seed)
    tc_t = np.zeros((n, n)) if treatment_transition_costs is None else treatment_transition_costs
    tc_c = np.zeros((n, n)) if comparator_transition_costs is None else comparator_transition_costs
    t_cost, c_cost, t_qaly, c_qaly = [], [], [], []
    for _ in range(simulations):
        t_draw = _sample_generator(rng, tq, tcv)
        c_draw = _sample_generator(rng, cq, ccv)
        tr = run_multistate_model(
            names, t_draw, initial_distribution, state_costs, state_utilities,
            transition_costs=tc_t, horizon_years=horizon_years, cycle_years=cycle_years,
            cost_discount_rate=cost_discount_rate, utility_discount_rate=utility_discount_rate,
        )
        cr = run_multistate_model(
            names, c_draw, initial_distribution, state_costs, state_utilities,
            transition_costs=tc_c, horizon_years=horizon_years, cycle_years=cycle_years,
            cost_discount_rate=cost_discount_rate, utility_discount_rate=utility_discount_rate,
        )
        t_cost.append(tr.discounted_cost)
        c_cost.append(cr.discounted_cost)
        t_qaly.append(tr.discounted_qalys)
        c_qaly.append(cr.discounted_qalys)
    t_cost = np.asarray(t_cost)
    c_cost = np.asarray(c_cost)
    t_qaly = np.asarray(t_qaly)
    c_qaly = np.asarray(c_qaly)
    dc = t_cost - c_cost
    dq = t_qaly - c_qaly
    dnmb = willingness_to_pay * dq - dc
    return MultiStatePSAResult(
        incremental_cost=dc, incremental_qalys=dq, incremental_nmb=dnmb,
        probability_cost_effective=float(np.mean(dnmb > 0)),
        cost_interval=tuple(float(x) for x in np.percentile(dc, [2.5, 97.5])),
        qaly_interval=tuple(float(x) for x in np.percentile(dq, [2.5, 97.5])),
        nmb_interval=tuple(float(x) for x in np.percentile(dnmb, [2.5, 97.5])),
        treatment_cost=t_cost, comparator_cost=c_cost,
        treatment_qalys=t_qaly, comparator_qalys=c_qaly,
        simulations=int(simulations), seed=int(seed),
        willingness_to_pay=float(willingness_to_pay),
    )


@dataclass(frozen=True)
class MultiStateEmpiricalPSAResult:
    """Comparative economic PSA driven by patient-bootstrap generator draws."""
    incremental_cost: np.ndarray
    incremental_qalys: np.ndarray
    incremental_nmb: np.ndarray
    probability_cost_effective: float
    cost_interval: tuple[float, float]
    qaly_interval: tuple[float, float]
    nmb_interval: tuple[float, float]
    treatment_cost: np.ndarray
    comparator_cost: np.ndarray
    treatment_qalys: np.ndarray
    comparator_qalys: np.ndarray
    simulations: int
    seed: int
    willingness_to_pay: float
    treatment_source_draws: int
    comparator_source_draws: int


def run_multistate_empirical_psa(
    states,
    treatment_generator_draws,
    comparator_generator_draws,
    initial_distribution,
    state_costs,
    state_utilities,
    treatment_transition_costs=None,
    comparator_transition_costs=None,
    *,
    horizon_years=10.0,
    cycle_years=1.0 / 12.0,
    cost_discount_rate=0.035,
    utility_discount_rate=0.035,
    willingness_to_pay=30000.0,
    simulations=1000,
    seed=2026,
) -> MultiStateEmpiricalPSAResult:
    """Propagate patient-cluster bootstrap generator draws into economic PSA.

    Treatment and comparator empirical draws are sampled independently with
    replacement. Each supplied matrix must be a valid generator for the
    declared state order. This method preserves empirical joint dependence
    between transition intensities within each arm; it does not create
    cross-arm pairing or propagate uncertainty in rewards and other inputs.
    """
    names = tuple(str(s).strip() for s in states)
    n = len(names)
    if n < 2 or any(not x for x in names) or len(set(names)) != n:
        raise ValueError("Provide at least two unique, non-empty state names.")
    treatment_draws = np.asarray(treatment_generator_draws, dtype=float)
    comparator_draws = np.asarray(comparator_generator_draws, dtype=float)
    for label, draws in (("Treatment", treatment_draws), ("Comparator", comparator_draws)):
        if draws.ndim != 3 or draws.shape[1:] != (n, n) or draws.shape[0] < 2:
            raise ValueError(f"{label} bootstrap draws must contain at least two {n}x{n} generator matrices.")
        if not np.all(np.isfinite(draws)):
            raise ValueError(f"{label} bootstrap draws must be finite.")
        for matrix in draws:
            _validate_generator(matrix, n)
    if not isinstance(simulations, (int, np.integer)) or isinstance(simulations, bool) or not 100 <= simulations <= 10000:
        raise ValueError("PSA simulations must be an integer between 100 and 10,000.")
    if not isinstance(seed, (int, np.integer)) or isinstance(seed, bool) or seed < 0:
        raise ValueError("PSA seed must be a non-negative integer.")
    if not math.isfinite(willingness_to_pay) or willingness_to_pay < 0:
        raise ValueError("Willingness-to-pay must be finite and non-negative.")
    rng = np.random.default_rng(int(seed))
    treatment_indices = rng.integers(0, len(treatment_draws), size=int(simulations))
    comparator_indices = rng.integers(0, len(comparator_draws), size=int(simulations))
    tc_t = np.zeros((n, n)) if treatment_transition_costs is None else treatment_transition_costs
    tc_c = np.zeros((n, n)) if comparator_transition_costs is None else comparator_transition_costs
    t_cost, c_cost, t_qaly, c_qaly = [], [], [], []
    for ti, ci in zip(treatment_indices, comparator_indices):
        tr = run_multistate_model(
            names, treatment_draws[ti], initial_distribution, state_costs, state_utilities,
            transition_costs=tc_t, horizon_years=horizon_years, cycle_years=cycle_years,
            cost_discount_rate=cost_discount_rate, utility_discount_rate=utility_discount_rate,
        )
        cr = run_multistate_model(
            names, comparator_draws[ci], initial_distribution, state_costs, state_utilities,
            transition_costs=tc_c, horizon_years=horizon_years, cycle_years=cycle_years,
            cost_discount_rate=cost_discount_rate, utility_discount_rate=utility_discount_rate,
        )
        t_cost.append(tr.discounted_cost)
        c_cost.append(cr.discounted_cost)
        t_qaly.append(tr.discounted_qalys)
        c_qaly.append(cr.discounted_qalys)
    t_cost = np.asarray(t_cost)
    c_cost = np.asarray(c_cost)
    t_qaly = np.asarray(t_qaly)
    c_qaly = np.asarray(c_qaly)
    dc = t_cost - c_cost
    dq = t_qaly - c_qaly
    dnmb = float(willingness_to_pay) * dq - dc
    return MultiStateEmpiricalPSAResult(
        incremental_cost=dc, incremental_qalys=dq, incremental_nmb=dnmb,
        probability_cost_effective=float(np.mean(dnmb > 0)),
        cost_interval=tuple(float(x) for x in np.percentile(dc, [2.5, 97.5])),
        qaly_interval=tuple(float(x) for x in np.percentile(dq, [2.5, 97.5])),
        nmb_interval=tuple(float(x) for x in np.percentile(dnmb, [2.5, 97.5])),
        treatment_cost=t_cost, comparator_cost=c_cost,
        treatment_qalys=t_qaly, comparator_qalys=c_qaly,
        simulations=int(simulations), seed=int(seed),
        willingness_to_pay=float(willingness_to_pay),
        treatment_source_draws=len(treatment_draws),
        comparator_source_draws=len(comparator_draws),
    )
