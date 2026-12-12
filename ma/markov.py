"""Cohort state-transition (Markov) modelling.

Nothing here imports Streamlit: the engine takes numbers and small dataclasses
and returns numbers, so the maths can be unit-tested directly (see
tests/test_markov.py) and reused from a notebook. The page in ma/pages/markov.py
only collects inputs and formats these results.

Conventions used throughout (these are the ones an HTA reviewer checks):
  * ``transition[i, j]`` is the probability of moving FROM state i TO state j
    during one cycle. Every row must sum to 1.
  * ``State.cost`` is the cost of being in the state for one cycle.
  * ``State.utility`` is a per-year health utility weight, so QALYs accrued in a
    cycle are ``utility x cycle_length``.
  * ``half_cycle`` corrects for the fact that transitions are assumed to happen
    at the end of a cycle: a patient contributes half a cycle of cost and QALYs
    in the cycle they enter a state and half in the cycle they leave it. Without
    it a model systematically overstates early exposure.
  * Costs and QALYs are discounted at the mid-point of the cycle in which they
    accrue, which is the standard pairing for half-cycle correction.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Iterable, Sequence

import numpy as np

TOL = 1e-9


# ---------------------------------------------------------------------------
# States and model definition
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class State:
    """One health state.

    ``cost`` is per cycle in the model's currency; ``utility`` is a per-year
    weight (0 = full health, 1 = full health) used to accrue QALYs. ``dead`` marks
    the state that means the patient has died: it must be absorbing, and time in
    it is excluded from life-years.
    """

    name: str
    cost: float = 0.0
    utility: float = 1.0
    note: str = ""
    dead: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("state name must be a non-empty string")
        if not np.isfinite(float(self.cost)):
            raise ValueError(f"{self.name}: state cost must be finite")
        if not np.isfinite(float(self.utility)) or float(self.utility) > 1.0:
            raise ValueError(f"{self.name}: utility must be finite and no greater than 1")


def validate_transition(matrix: Sequence[Sequence[float]], tol: float = 1e-6) -> np.ndarray:
    """Check a transition matrix and return it as a float array.

    Raises ValueError for a non-square matrix, negative probabilities, or any
    row that does not sum to 1. These are the three errors that silently break a
    published model, so they are rejected rather than quietly renormalised.
    """
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2 or m.shape[0] != m.shape[1]:
        raise ValueError(f"transition matrix must be square, got shape {m.shape}")
    if not np.isfinite(m).all():
        raise ValueError("transition matrix contains a non-finite value")
    if (m < -tol).any():
        raise ValueError("transition matrix contains a negative probability")
    rows = m.sum(axis=1)
    bad = np.where(np.abs(rows - 1.0) > tol)[0]
    if len(bad):
        raise ValueError(
            "each transition row must sum to 1; row "
            f"{int(bad[0])} sums to {rows[bad[0]]:.6f}"
        )
    return np.clip(m, 0.0, None)


def validate_cohort(start: Sequence[float], n_states: int, tol: float = 1e-6) -> np.ndarray:
    """Check the starting distribution and return it normalised to sum to 1."""
    s = np.asarray(start, dtype=float)
    if s.shape != (n_states,):
        raise ValueError(f"starting distribution must have {n_states} entries, got {s.shape}")
    if not np.isfinite(s).all():
        raise ValueError("starting distribution contains a non-finite share")
    if (s < -tol).any():
        raise ValueError("starting distribution contains a negative share")
    total = s.sum()
    if total <= 0:
        raise ValueError("starting distribution must place at least one patient somewhere")
    return s / total


@dataclass(frozen=True)
class MarkovModel:
    """A cohort model for one strategy."""

    name: str
    states: tuple[State, ...]
    transition: np.ndarray
    start: tuple[float, ...]
    cycles: int = 20
    cycle_length: float = 1.0
    discount_rate: float = 0.035
    half_cycle: bool = True

    def __post_init__(self) -> None:
        n = len(self.states)
        if n < 2:
            raise ValueError("a Markov model needs at least two states")
        if len({state.name for state in self.states}) != n:
            raise ValueError("Markov state names must be unique")
        if isinstance(self.cycles, bool) or not isinstance(self.cycles, (int, np.integer)) or self.cycles < 1:
            raise ValueError("cycles must be a positive integer")
        m = validate_transition(self.transition)
        if m.shape != (n, n):
            raise ValueError(f"transition matrix must be {n}x{n} for {n} states, got {m.shape}")
        if self.cycles < 1:
            raise ValueError("cycles must be at least 1")
        if not np.isfinite(float(self.cycle_length)) or self.cycle_length <= 0:
            raise ValueError("cycle_length must be finite and positive")
        if not np.isfinite(float(self.discount_rate)) or not 0 <= self.discount_rate < 1:
            raise ValueError("discount_rate must be finite and between 0 and 1")
        for i, state in enumerate(self.states):
            if state.dead and not np.isclose(m[i, i], 1.0):
                raise ValueError(
                    f"{state.name!r} is marked dead but a patient can leave it; "
                    "a dead state must be absorbing (self-transition of 1)"
                )
        object.__setattr__(self, "transition", m)
        object.__setattr__(self, "start", tuple(validate_cohort(self.start, n)))

    # -- convenience -------------------------------------------------------
    @property
    def n_states(self) -> int:
        return len(self.states)

    @property
    def state_names(self) -> tuple[str, ...]:
        return tuple(s.name for s in self.states)

    @property
    def cost_vector(self) -> np.ndarray:
        return np.array([s.cost for s in self.states], dtype=float)

    @property
    def utility_vector(self) -> np.ndarray:
        return np.array([s.utility for s in self.states], dtype=float)

    @property
    def horizon_years(self) -> float:
        return self.cycles * self.cycle_length

    def index(self, name: str) -> int:
        """Position of a state by name, so pages never rely on hard-coded rows."""
        try:
            return self.state_names.index(name)
        except ValueError:
            raise ValueError(f"no state named {name!r} in model {self.name!r}") from None

    def absorbing_states(self) -> tuple[str, ...]:
        """States a patient cannot leave (self-transition of 1)."""
        return tuple(s.name for i, s in enumerate(self.states) if np.isclose(self.transition[i, i], 1.0))

    def with_states(self, **changes: float) -> "MarkovModel":
        """Return a copy with one state's ``cost`` or ``utility`` replaced.

        ``model.with_states(**{"On treatment__cost": 2000})`` is the readable
        form used by the page: the key is ``<state name>__<field>``.
        """
        states = list(self.states)
        for key, value in changes.items():
            if "__" not in key:
                raise ValueError(f"expected '<state>__cost' or '<state>__utility', got {key!r}")
            name, attr = key.rsplit("__", 1)
            if attr not in {"cost", "utility"}:
                raise ValueError(f"cannot set {attr!r}; only cost and utility")
            idx = self.index(name)
            states[idx] = replace(states[idx], **{attr: float(value)})
        return replace(self, states=tuple(states))

    def with_transition(self, frm: str, to: str, value: float) -> "MarkovModel":
        """Return a copy with one cell changed; the rest of the row is rescaled.

        Raising a single transition would otherwise leave the row above 1. The
        remaining cells are rescaled proportionally, which is what a modeller
        does when they say "discontinuation rises to 15%".
        """
        i, j = self.index(frm), self.index(to)
        value = float(value)
        if not 0.0 <= value <= 1.0:
            raise ValueError("a transition probability must be between 0 and 1")
        m = np.array(self.transition, dtype=float)
        others = np.ones(self.n_states, dtype=bool)
        others[j] = False
        remaining = m[i, others].sum()
        target = 1.0 - value
        if remaining <= TOL:
            if target > TOL:
                raise ValueError(
                    f"cannot set {frm!r} -> {to!r} to {value}: the other transitions out of "
                    f"{frm!r} are all zero, so the row cannot reach 1"
                )
            m[i, others] = 0.0
        else:
            m[i, others] = m[i, others] / remaining * target
        m[i, j] = value
        return replace(self, transition=m)

    def with_settings(self, **kwargs: float) -> "MarkovModel":
        """Return a copy with model-level settings replaced (cycles, discount_rate, ...)."""
        return replace(self, **{k: (int(v) if k == "cycles" else float(v)) for k, v in kwargs.items()})


# ---------------------------------------------------------------------------
# Cohort trace and accrual
# ---------------------------------------------------------------------------


def cohort_trace(model: MarkovModel) -> np.ndarray:
    """Cohort share in every state at the start and end of every cycle.

    Shape ``(cycles + 1, n_states)``; row 0 is the starting distribution and
    each row sums to 1 (allowing for floating point).
    """
    trace = np.zeros((model.cycles + 1, model.n_states), dtype=float)
    trace[0] = np.asarray(model.start, dtype=float)
    m = model.transition
    for t in range(model.cycles):
        trace[t + 1] = trace[t] @ m
    return trace


def cycle_exposure(model: MarkovModel, trace: np.ndarray | None = None) -> np.ndarray:
    """Cohort-time exposed to each state per cycle, used to accrue cost and QALYs.

    With ``half_cycle`` this is the average of the start and end distribution of
    the cycle, so a patient who leaves a state mid-cycle contributes half a
    cycle there. Shape ``(cycles, n_states)``.
    """
    tr = cohort_trace(model) if trace is None else np.asarray(trace, dtype=float)
    if model.half_cycle:
        return (tr[:-1] + tr[1:]) / 2.0
    return tr[:-1]


def discount_factors(model: MarkovModel) -> np.ndarray:
    """One discount factor per cycle.

    With half-cycle correction, flows accrue at the mid-point of the cycle:
    ``1 / (1 + r) ** ((t + 0.5) * cycle_length)``. Without it, the cycle start
    is used.
    """
    offset = 0.5 if model.half_cycle else 0.0
    times = (np.arange(model.cycles) + offset) * model.cycle_length
    return 1.0 / (1.0 + model.discount_rate) ** times


@dataclass(frozen=True)
class CycleFlow:
    """Cost and QALYs accrued in one cycle, discounted and undiscounted."""

    cycle: int
    years: float
    cost: float
    qaly: float
    discounted_cost: float
    discounted_qaly: float


@dataclass(frozen=True)
class CohortResult:
    """Everything the page needs from one strategy, and nothing it does not."""

    model_name: str
    state_names: tuple[str, ...]
    trace: np.ndarray            # (cycles + 1, n_states) end-of-cycle shares
    exposure: np.ndarray         # (cycles, n_states) accrued cohort-time
    flows: tuple[CycleFlow, ...]
    discounted_cost: float
    discounted_qaly: float
    undiscounted_cost: float
    undiscounted_qaly: float
    cycle_length: float = 1.0
    dead: tuple[int, ...] = ()        # states flagged State(dead=True)

    @property
    def total_cost(self) -> float:
        return self.discounted_cost

    @property
    def total_qaly(self) -> float:
        return self.discounted_qaly

    @property
    def cohort_time(self) -> float:
        """Total cohort-time in years, including time spent dead."""
        return float(self.exposure.sum()) * self.cycle_length

    @property
    def life_years(self) -> float:
        """Years alive per patient: cohort-time outside the states marked dead.

        Counting the dead state here would make every strategy look identical, so
        it is excluded.
        """
        alive = float(self.exposure.sum())
        if self.dead:
            alive -= float(self.exposure[:, list(self.dead)].sum())
        return alive * self.cycle_length

    def time_in_state(self, cycle_length: float | None = None) -> dict[str, float]:
        """Undiscounted cohort-time (in years) spent in each state, dead included."""
        length = self.cycle_length if cycle_length is None else float(cycle_length)
        totals = self.exposure.sum(axis=0) * length
        return {name: float(v) for name, v in zip(self.state_names, totals)}

    def trace_frame(self) -> dict[str, np.ndarray]:
        """Column-oriented trace, ready for a chart or a table."""
        return {name: self.trace[:, i] for i, name in enumerate(self.state_names)}


def evaluate(model: MarkovModel) -> CohortResult:
    """Run the cohort through the model and accrue discounted cost and QALYs."""
    trace = cohort_trace(model)
    exposure = cycle_exposure(model, trace)
    dfs = discount_factors(model)
    cost = exposure @ model.cost_vector
    qaly = exposure @ model.utility_vector * model.cycle_length
    flows = tuple(
        CycleFlow(
            cycle=t + 1,
            years=(t + 0.5) * model.cycle_length if model.half_cycle else t * model.cycle_length,
            cost=float(cost[t]),
            qaly=float(qaly[t]),
            discounted_cost=float(cost[t] * dfs[t]),
            discounted_qaly=float(qaly[t] * dfs[t]),
        )
        for t in range(model.cycles)
    )
    return CohortResult(
        model_name=model.name,
        state_names=model.state_names,
        trace=trace,
        exposure=exposure,
        flows=flows,
        discounted_cost=float((cost * dfs).sum()),
        discounted_qaly=float((qaly * dfs).sum()),
        undiscounted_cost=float(cost.sum()),
        undiscounted_qaly=float(qaly.sum()),
        cycle_length=model.cycle_length,
        dead=tuple(i for i, s in enumerate(model.states) if s.dead),
    )


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Comparison:
    """Incremental results of a treatment versus a comparator."""

    treatment: CohortResult
    control: CohortResult
    threshold: float = 30_000.0

    def __post_init__(self) -> None:
        if not np.isfinite(float(self.threshold)) or self.threshold < 0:
            raise ValueError("willingness-to-pay threshold must be finite and non-negative")

    @property
    def incremental_cost(self) -> float:
        return self.treatment.discounted_cost - self.control.discounted_cost

    @property
    def incremental_qaly(self) -> float:
        return self.treatment.discounted_qaly - self.control.discounted_qaly

    @property
    def icer(self) -> float:
        """Incremental cost per QALY; ``inf`` when there is no health gain."""
        dq = self.incremental_qaly
        if dq <= TOL:
            return float("inf")
        return self.incremental_cost / dq

    def net_monetary_benefit(self, wtp: float | None = None) -> float:
        wtp = self.threshold if wtp is None else float(wtp)
        return self.incremental_qaly * wtp - self.incremental_cost

    def status(self, wtp: float | None = None) -> str:
        """Plain-language position: dominant, dominated, cost-effective or not.

        Dominance is judged on sign alone (cheaper AND more effective), so it is
        reported before any threshold is applied.
        """
        dc, dq = self.incremental_cost, self.incremental_qaly
        if dc < -TOL and dq > TOL:
            return "Dominant"
        if dc > TOL and dq < -TOL:
            return "Dominated"
        wtp = self.threshold if wtp is None else float(wtp)
        if dq <= TOL:
            return "No health gain"
        return "Cost-effective" if dc / dq <= wtp else "Above threshold"

    def incremental_frame(self) -> dict[str, float]:
        return {
            "Incremental cost": self.incremental_cost,
            "Incremental QALYs": self.incremental_qaly,
            "ICER": self.icer,
        }


def compare(treatment: MarkovModel, control: MarkovModel, threshold: float = 30_000.0) -> Comparison:
    """Evaluate two models and compare them."""
    return Comparison(evaluate(treatment), evaluate(control), float(threshold))


# ---------------------------------------------------------------------------
# One-way sensitivity
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Lever:
    """One parameter moved between two plausible values.

    ``apply(model, value)`` returns a copy of the model with the parameter set to
    ``value``; the engine calls it twice, once per end of the range.
    """

    label: str
    low: float
    high: float
    apply: Callable[[MarkovModel, float], MarkovModel]
    unit: str = ""


@dataclass(frozen=True)
class SensitivityBar:
    """How far the ICER moves when one lever is pushed to its extremes."""

    label: str
    low_value: float
    high_value: float
    icer_low: float
    icer_high: float
    unit: str = ""

    @property
    def swing(self) -> float:
        if not (np.isfinite(self.icer_low) and np.isfinite(self.icer_high)):
            return float("inf")
        return abs(self.icer_high - self.icer_low)


def one_way_sensitivity(treatment: MarkovModel, control: MarkovModel,
                        levers: Iterable[Lever], threshold: float = 30_000.0
                        ) -> tuple[float, list[SensitivityBar]]:
    """Base-case ICER plus one bar per lever, largest swing first.

    Each lever is applied to both models, which is what a shared parameter (a
    discount rate, a state cost, a transition probability) does.
    """
    base = compare(treatment, control, threshold).icer
    bars: list[SensitivityBar] = []
    for lever in levers:
        if np.isclose(lever.low, lever.high):
            continue
        low = compare(lever.apply(treatment, lever.low), lever.apply(control, lever.low), threshold).icer
        high = compare(lever.apply(treatment, lever.high), lever.apply(control, lever.high), threshold).icer
        bars.append(SensitivityBar(lever.label, lever.low, lever.high, low, high, lever.unit))
    bars.sort(key=lambda b: b.swing, reverse=True)
    return base, bars


def cost_lever(state: str, low: float, high: float, label: str | None = None) -> Lever:
    """A lever that moves one state's per-cycle cost."""
    return Lever(
        label=label or f"{state} cost",
        low=float(low),
        high=float(high),
        apply=lambda m, v: m.with_states(**{f"{state}__cost": v}),
        unit="cost",
    )


def utility_lever(state: str, low: float, high: float, label: str | None = None) -> Lever:
    """A lever that moves one state's utility weight."""
    return Lever(
        label=label or f"{state} utility",
        low=float(low),
        high=float(high),
        apply=lambda m, v: m.with_states(**{f"{state}__utility": v}),
        unit="utility",
    )


def transition_lever(frm: str, to: str, low: float, high: float, label: str | None = None) -> Lever:
    """A lever that moves one transition probability (the row is rescaled)."""
    return Lever(
        label=label or f"{frm} -> {to}",
        low=float(low),
        high=float(high),
        apply=lambda m, v: m.with_transition(frm, to, v),
        unit="probability",
    )


def discount_lever(low: float = 0.0, high: float = 0.06) -> Lever:
    """A lever on the discount rate, shared by both arms."""
    return Lever(
        label="Discount rate",
        low=float(low),
        high=float(high),
        apply=lambda m, v: m.with_settings(discount_rate=v),
        unit="rate",
    )


# ---------------------------------------------------------------------------
# The teaching case
# ---------------------------------------------------------------------------


def example_models() -> tuple[MarkovModel, MarkovModel]:
    """Tirzepatide versus standard care, annual cycles, three states.

    The same state space is used for both arms so the comparison is like-for-like:
    ``On treatment`` is the drug state, ``Off treatment`` is standard care (or
    post-discontinuation care), and ``Dead`` is absorbing. Numbers are round and
    illustrative — the page lets the learner replace every one of them.
    """
    states = (
        State("On treatment", cost=1875.0, utility=0.78,
              note="Net annual price plus monitoring, utility on therapy"),
        State("Off treatment", cost=1450.0, utility=0.70,
              note="Standard care; also the post-discontinuation state"),
        State("Dead", cost=0.0, utility=0.0, note="Absorbing", dead=True),
    )
    treated = MarkovModel(
        name="Tirzepatide",
        states=states,
        transition=np.array([
            [0.860, 0.115, 0.025],   # On treatment -> On / Off / Dead
            [0.000, 0.945, 0.055],   # Off treatment -> Off / Dead
            [0.000, 0.000, 1.000],   # Dead -> Dead
        ]),
        start=(1.0, 0.0, 0.0),
        cycles=20,
        cycle_length=1.0,
        discount_rate=0.035,
    )
    control = MarkovModel(
        name="Standard care",
        states=states,
        transition=np.array([
            [0.860, 0.115, 0.025],   # unreachable from this start state, but kept
            [0.000, 0.955, 0.045],   # well-formed so a shared lever can move it
            [0.000, 0.000, 1.000],
        ]),
        start=(0.0, 1.0, 0.0),
        cycles=20,
        cycle_length=1.0,
        discount_rate=0.035,
    )
    return treated, control


def example_levers(treated: MarkovModel, control: MarkovModel) -> list[Lever]:
    """The levers the page offers by default, chosen because they drive the answer."""
    return [
        cost_lever("On treatment", 1200.0, 2600.0, "Net annual price (on treatment)"),
        transition_lever("On treatment", "Off treatment", 0.06, 0.20, "Annual discontinuation"),
        utility_lever("On treatment", 0.74, 0.84, "Utility on treatment"),
        utility_lever("Off treatment", 0.66, 0.74, "Utility off treatment"),
        discount_lever(0.0, 0.06),
    ]
