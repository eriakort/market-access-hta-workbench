"""Pure market-access maths shared by the practice modules.

Nothing in this file imports Streamlit. Every function takes numbers or small
dataclasses and returns numbers, so the maths can be unit-tested directly
(see tests/test_model.py) and reused from a notebook. The pages in ma/pages/
only collect inputs and format these results.

Four blocks:
  1. cost-effectiveness primitives   — ICER, NMB, threshold price
  2. probabilistic sensitivity analysis — sampling, PSA, CEAC, EVPI, tornado
  3. gross-to-net                    — rebate waterfall from WAC to net price
  4. patient access                  — segment coverage, funnel, negotiation
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping, Sequence

import numpy as np

# ---------------------------------------------------------------------------
# 1. Cost-effectiveness primitives
# ---------------------------------------------------------------------------


def icer(incremental_cost: float, incremental_qaly: float) -> float:
    """Incremental cost per QALY gained.

    Returns ``inf`` when there is no health gain, which is how a payer reads a
    dominated or non-inferior option: no amount of money buys a QALY here.
    """
    if incremental_qaly <= 0:
        return float("inf")
    return incremental_cost / incremental_qaly


def net_monetary_benefit(incremental_cost: float, incremental_qaly: float, wtp: float) -> float:
    """Value of a strategy at a willingness-to-pay threshold, in currency."""
    return incremental_qaly * wtp - incremental_cost


def threshold_price(other_costs: float, qaly_gain: float, wtp: float) -> float:
    """Drug price at which net monetary benefit is exactly zero.

    ``other_costs`` is everything in the incremental cost *except* the drug
    price, so this is the most a payer should pay for the health gain.
    """
    if qaly_gain <= 0:
        return 0.0
    return max(0.0, wtp * qaly_gain - other_costs)


# ---------------------------------------------------------------------------
# 2. Probabilistic sensitivity analysis
# ---------------------------------------------------------------------------

#: Distribution specifications, as used by ``sample_parameters``.
#: ``{"dist": "normal", "mean": 1875, "sd": 300}``
#: ``{"dist": "gamma", "mean": 0.06, "sd": 0.02}``
#: ``{"dist": "beta", "mean": 0.62, "sd": 0.10}``
#: ``{"dist": "lognormal", "mean": 4200, "sd": 900}``
#: ``{"dist": "uniform", "low": 0.5, "high": 1.5}``
#: ``{"dist": "fixed", "value": 10}``
#: Any spec may also carry ``min`` / ``max`` clamps.
DistSpec = Mapping[str, Mapping[str, float]]


def _beta_params(mean: float, sd: float) -> tuple[float, float]:
    if not 0 < mean < 1:
        raise ValueError(f"beta mean must be between 0 and 1, got {mean}")
    var = sd ** 2
    if var <= 0 or var >= mean * (1 - mean):
        raise ValueError(f"beta sd {sd} is impossible for mean {mean}")
    a = mean * (mean * (1 - mean) / var - 1)
    return a, a * (1 - mean) / mean


def validate_distribution_spec(spec: DistSpec) -> None:
    """Reject malformed or mathematically impossible PSA parameter distributions."""
    if not isinstance(spec, Mapping) or not spec:
        raise ValueError("distribution spec must be a non-empty mapping")
    allowed = {"fixed", "normal", "lognormal", "gamma", "beta", "scaled_beta", "uniform"}
    for name, d in spec.items():
        if not isinstance(name, str) or not name or not isinstance(d, Mapping):
            raise ValueError("each distribution needs a non-empty name and mapping")
        kind = d.get("dist")
        if kind not in allowed:
            raise ValueError(f"unknown distribution {kind!r} for {name}")
        required = {
            "fixed": ("value",), "normal": ("mean", "sd"),
            "lognormal": ("mean", "sd"), "gamma": ("mean", "sd"),
            "beta": ("mean", "sd"), "scaled_beta": ("low", "high", "mean", "sd"),
            "uniform": ("low", "high"),
        }[kind]
        try:
            values = {key: float(d[key]) for key in required}
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{name}: {kind} distribution is missing numeric parameters") from None
        if not np.isfinite(list(values.values())).all():
            raise ValueError(f"{name}: distribution parameters must be finite")
        if kind == "fixed":
            pass
        elif kind in {"normal", "lognormal", "gamma", "beta"}:
            mean, sd = values["mean"], values["sd"]
            if sd < 0 or (kind in {"gamma", "beta"} and sd == 0):
                raise ValueError(f"{name}: standard deviation must be positive")
            if kind in {"lognormal", "gamma"} and mean <= 0:
                raise ValueError(f"{name}: mean must be positive")
            if kind == "beta":
                if not 0 < mean < 1:
                    raise ValueError(f"{name}: beta mean must be between 0 and 1")
                if sd ** 2 >= mean * (1 - mean):
                    raise ValueError(f"{name}: beta standard deviation is impossible")
        elif kind == "scaled_beta":
            low, high, mean, sd = values["low"], values["high"], values["mean"], values["sd"]
            if low >= high or not low < mean < high:
                raise ValueError(f"{name}: scaled beta mean must be strictly between low and high")
            if sd <= 0 or sd ** 2 >= (mean - low) * (high - mean):
                raise ValueError(f"{name}: scaled beta standard deviation is impossible")
        elif kind == "uniform" and values["low"] >= values["high"]:
            raise ValueError(f"{name}: uniform low must be below high")
        lower, upper = d.get("min"), d.get("max")
        if lower is not None and not np.isfinite(float(lower)):
            raise ValueError(f"{name}: minimum clamp must be finite")
        if upper is not None and not np.isfinite(float(upper)):
            raise ValueError(f"{name}: maximum clamp must be finite")
        if lower is not None and upper is not None and float(lower) > float(upper):
            raise ValueError(f"{name}: minimum clamp exceeds maximum clamp")


def _draw(rng: np.random.Generator, d: Mapping[str, float], n: int) -> np.ndarray:
    kind = d["dist"]
    if kind == "fixed":
        arr = np.full(n, float(d["value"]))
    elif kind == "normal":
        arr = rng.normal(float(d["mean"]), float(d["sd"]), n)
    elif kind == "lognormal":
        mean, sd = float(d["mean"]), float(d["sd"])
        if mean <= 0:
            raise ValueError("lognormal mean must be positive")
        sigma2 = np.log1p((sd / mean) ** 2)
        arr = rng.lognormal(np.log(mean) - sigma2 / 2, sigma2 ** 0.5, n)
    elif kind == "gamma":
        mean, sd = float(d["mean"]), float(d["sd"])
        if mean <= 0 or sd <= 0:
            raise ValueError("gamma needs a positive mean and sd")
        arr = rng.gamma((mean / sd) ** 2, sd ** 2 / mean, n)
    elif kind == "beta":
        a, b = _beta_params(float(d["mean"]), float(d["sd"]))
        arr = rng.beta(a, b, n)
    elif kind == "scaled_beta":
        low, high = float(d["low"]), float(d["high"])
        mean = (float(d["mean"]) - low) / (high - low)
        sd = float(d["sd"]) / (high - low)
        a, b = _beta_params(mean, sd)
        arr = low + (high - low) * rng.beta(a, b, n)
    elif kind == "uniform":
        arr = rng.uniform(float(d["low"]), float(d["high"]), n)
    else:
        raise ValueError(f"unknown distribution {kind!r}")
    if d.get("min") is not None:
        arr = np.maximum(arr, float(d["min"]))
    if d.get("max") is not None:
        arr = np.minimum(arr, float(d["max"]))
    return arr


def sample_parameters(spec: DistSpec, n: int = 2000, seed: int = 7) -> dict[str, np.ndarray]:
    """Draw independent parameter samples reproducibly after validating every specification."""
    if isinstance(n, bool) or int(n) != n or n < 1:
        raise ValueError("n must be a positive integer")
    validate_distribution_spec(spec)
    rng = np.random.default_rng(int(seed))
    draws = {name: _draw(rng, d, int(n)) for name, d in spec.items()}
    for name, values in draws.items():
        if values.shape != (int(n),) or not np.isfinite(values).all():
            raise ValueError(f"{name}: sampling produced an invalid parameter vector")
    return draws


def central_value(d: Mapping[str, float]) -> float:
    """The base-case value of one parameter (the mean, or the midpoint)."""
    kind = d["dist"]
    if kind == "fixed":
        return float(d["value"])
    if kind == "uniform":
        return (float(d["low"]) + float(d["high"])) / 2
    return float(d["mean"])


def parameter_interval(d: Mapping[str, float], q: float = 0.025, n: int = 20000, seed: int = 11) -> tuple[float, float]:
    """The plausible range used for one-way (tornado) analysis."""
    arr = _draw(np.random.default_rng(seed), d, n)
    lo, hi = float(np.quantile(arr, q)), float(np.quantile(arr, 1 - q))
    return (lo, hi) if lo <= hi else (hi, lo)


@dataclass(frozen=True)
class Strategy:
    """A strategy whose cost and QALYs are computed from sampled parameters.

    Both callables receive the full parameter mapping (arrays of equal length)
    and must return arrays. Using callables rather than fixed coefficients lets
    a model multiply parameters together — e.g. events avoided x cost per event.
    """

    name: str
    cost: Callable[[Mapping[str, np.ndarray]], np.ndarray]
    qaly: Callable[[Mapping[str, np.ndarray]], np.ndarray]


@dataclass(frozen=True)
class PSAResult:
    names: tuple[str, ...]
    draws: Mapping[str, np.ndarray]
    cost: Mapping[str, np.ndarray]
    qaly: Mapping[str, np.ndarray]

    def incremental(self, ref: str) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
        """Incremental cost and QALYs of every other strategy versus ``ref``."""
        c0, q0 = self.cost[ref], self.qaly[ref]
        return ({n: self.cost[n] - c0 for n in self.names if n != ref},
                {n: self.qaly[n] - q0 for n in self.names if n != ref})

    def _nmb_stack(self, wtp: float) -> np.ndarray:
        return np.vstack([self.qaly[n] * wtp - self.cost[n] for n in self.names])

    def ce_probability(self, wtp: float) -> dict[str, float]:
        """Share of draws in which each strategy has the highest net benefit."""
        best = self._nmb_stack(wtp).argmax(axis=0)
        return {n: float((best == i).mean()) for i, n in enumerate(self.names)}

    def ceac(self, wtp_grid: Sequence[float]) -> dict[str, list[float]]:
        """Cost-effectiveness acceptability curve: probability CE per threshold."""
        out = {n: [] for n in self.names}
        for wtp in wtp_grid:
            for n, p in self.ce_probability(float(wtp)).items():
                out[n].append(p)
        return out

    def evpi(self, wtp: float) -> float:
        """Expected value of perfect information, per patient."""
        nmb = self._nmb_stack(wtp)
        return float(nmb.max(axis=0).mean() - nmb.mean(axis=1).max())

    def probability_mcse(self, wtp: float) -> dict[str, float]:
        """Monte Carlo standard error of each estimated CE probability."""
        probabilities = self.ce_probability(wtp)
        n = len(next(iter(self.cost.values())))
        return {name: float(np.sqrt(p * (1.0 - p) / n))
                for name, p in probabilities.items()}

    def probability_interval(self, wtp: float) -> dict[str, tuple[float, float]]:
        """Approximate 95% Monte Carlo interval (sampling error, not parameter uncertainty)."""
        probabilities = self.ce_probability(wtp)
        errors = self.probability_mcse(wtp)
        return {name: (max(0.0, p - 1.96 * errors[name]),
                       min(1.0, p + 1.96 * errors[name]))
                for name, p in probabilities.items()}


def run_psa(strategies: Sequence[Strategy], spec: DistSpec, n: int = 2000, seed: int = 7) -> PSAResult:
    """Run a probabilistic sensitivity analysis over ``strategies``."""
    if len(strategies) < 2:
        raise ValueError("a PSA needs at least two strategies")
    if isinstance(n, bool) or int(n) != n or n < 1:
        raise ValueError("n must be a positive integer")
    validate_distribution_spec(spec)
    names = [s.name for s in strategies]
    if len(set(names)) != len(names):
        raise ValueError("strategy names must be unique")
    draws = sample_parameters(spec, n=n, seed=seed)
    costs, qalys = {}, {}
    for strategy in strategies:
        try:
            costs[strategy.name] = np.asarray(strategy.cost(draws), dtype=float)
            qalys[strategy.name] = np.asarray(strategy.qaly(draws), dtype=float)
        except Exception as exc:
            raise ValueError(f"{strategy.name}: strategy calculation failed: {exc}") from exc
        for label, values in (("cost", costs[strategy.name]), ("QALY", qalys[strategy.name])):
            if values.shape != (int(n),):
                raise ValueError(f"{strategy.name}: {label} output must contain exactly {int(n)} draws")
            if not np.isfinite(values).all():
                raise ValueError(f"{strategy.name}: {label} output contains non-finite values")
    return PSAResult(names=tuple(names), draws=draws, cost=costs, qaly=qalys)


def _nmb_at(strategies: Sequence[Strategy], params: Mapping[str, float],
            ref: str, focus: str, wtp: float) -> float:
    """Net monetary benefit of ``focus`` versus ``ref`` with parameters fixed."""
    arrs = {k: np.array([float(v)]) for k, v in params.items()}
    by_name = {s.name: s for s in strategies}
    cost = {n: float(by_name[n].cost(arrs)[0]) for n in by_name}
    qaly = {n: float(by_name[n].qaly(arrs)[0]) for n in by_name}
    return net_monetary_benefit(cost[focus] - cost[ref], qaly[focus] - qaly[ref], wtp)


@dataclass(frozen=True)
class TornadoBar:
    """One parameter's swing in net monetary benefit across its plausible range."""

    parameter: str
    low_value: float
    high_value: float
    low_nmb: float
    high_nmb: float

    @property
    def swing(self) -> float:
        return abs(self.high_nmb - self.low_nmb)


def tornado(strategies: Sequence[Strategy], spec: DistSpec, ref: str, focus: str,
            wtp: float, q: float = 0.025) -> tuple[float, list[TornadoBar]]:
    """One-way sensitivity: hold everything at base case, move one parameter.

    Returns the base-case NMB and one bar per parameter, largest swing first —
    the order a reviewer reads a tornado diagram in.
    """
    central = {k: central_value(d) for k, d in spec.items()}
    base = _nmb_at(strategies, central, ref, focus, wtp)
    bars = []
    for name, d in spec.items():
        lo, hi = parameter_interval(d, q=q)
        if lo == hi:
            continue
        nmb_lo = _nmb_at(strategies, {**central, name: lo}, ref, focus, wtp)
        nmb_hi = _nmb_at(strategies, {**central, name: hi}, ref, focus, wtp)
        bars.append(TornadoBar(name, lo, hi, nmb_lo, nmb_hi))
    bars.sort(key=lambda b: b.swing, reverse=True)
    return base, bars


# ---------------------------------------------------------------------------
# 3. Gross-to-net
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GTNStep:
    label: str
    amount: float      # currency removed at this step
    running: float     # net price after this step
    note: str = ""


@dataclass(frozen=True)
class GTNResult:
    wac: float
    steps: tuple[GTNStep, ...]
    net: float

    @property
    def gtn_pct(self) -> float:
        """Gross-to-net spread as a share of WAC."""
        return 0.0 if self.wac <= 0 else (self.wac - self.net) / self.wac * 100

    @property
    def net_pct(self) -> float:
        return 0.0 if self.wac <= 0 else self.net / self.wac * 100


def gtn_waterfall(wac: float, levers: Sequence[Mapping[str, float]]) -> GTNResult:
    """Walk a list price down to net price.

    ``levers`` are applied in order. A ``pct`` lever is a percentage of WAC,
    which is how statutory rebates and discounts are usually quoted; an
    ``amount`` lever is a flat currency deduction. Net price is floored at zero.
    """
    if wac < 0:
        raise ValueError("WAC cannot be negative")
    net = float(wac)
    steps: list[GTNStep] = []
    for lever in levers:
        kind = lever.get("kind", "pct")
        value = float(lever["value"])
        if kind == "pct":
            amount = wac * value / 100
        elif kind == "amount":
            amount = value
        else:
            raise ValueError(f"unknown lever kind {kind!r}")
        amount = max(0.0, min(amount, net))
        net -= amount
        steps.append(GTNStep(str(lever["label"]), amount, net, str(lever.get("note", ""))))
    return GTNResult(float(wac), tuple(steps), net)


# ---------------------------------------------------------------------------
# 4. Patient access
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    """One payer segment and the friction a patient meets inside it."""

    name: str
    share: float          # share of addressable patients, 0-1
    covered: bool
    tier: int             # 1-4 on formulary, 0 = not covered
    pa_pass: float = 1.0        # share approved at prior authorisation
    step_pass: float = 1.0      # share that complete step therapy
    reauth_pass: float = 1.0    # share that survive reauthorisation
    adherence: float = 1.0      # share still on therapy at 12 months
    note: str = ""

    @property
    def access(self) -> float:
        """Probability a patient in this segment actually gets and stays on drug."""
        if not self.covered or self.tier == 0:
            return 0.0
        return self.pa_pass * self.step_pass * self.reauth_pass * self.adherence


def weighted_access(segments: Sequence[Segment]) -> float:
    """Patient-weighted access across segments (0-1)."""
    total = sum(s.share for s in segments)
    if total <= 0:
        return 0.0
    return sum(s.share * s.access for s in segments) / total


def tier_mix(segments: Sequence[Segment]) -> dict[int, float]:
    """Share of the population sitting at each formulary tier (0 = excluded)."""
    total = sum(s.share for s in segments)
    mix: dict[int, float] = {}
    for s in segments:
        tier = s.tier if s.covered else 0
        mix[tier] = mix.get(tier, 0.0) + (s.share / total if total else 0.0)
    return dict(sorted(mix.items()))


def patient_flow(start: float, segment: Segment) -> list[tuple[str, float]]:
    """The funnel from eligible patient to patient still treated at 12 months."""
    stages = [("Diagnosed and eligible", start)]
    remaining = start if segment.covered and segment.tier else 0.0
    stages.append(("Covered and on formulary", remaining))
    for label, rate in (("Prior authorisation approved", segment.pa_pass),
                        ("Step therapy completed", segment.step_pass),
                        ("Reauthorisation approved", segment.reauth_pass),
                        ("Still on therapy at 12 months", segment.adherence)):
        remaining *= rate
        stages.append((label, remaining))
    return stages


@dataclass(frozen=True)
class Offer:
    round: int
    party: str      # "company" or "payer"
    price: float


@dataclass
class Negotiation:
    """A two-party price negotiation with a visible zone of possible agreement."""

    list_price: float
    company_floor: float        # lowest price the company can accept
    payer_reservation: float    # highest price the payer will pay
    offers: list[Offer] = field(default_factory=list)
    max_rounds: int = 5

    @property
    def zopa(self) -> tuple[float, float] | None:
        """The overlap between floor and reservation, if there is one."""
        if self.company_floor <= self.payer_reservation:
            return (self.company_floor, self.payer_reservation)
        return None

    @property
    def last_offer(self) -> Offer | None:
        return self.offers[-1] if self.offers else None

    @property
    def agreed_price(self) -> float | None:
        last = self.last_offer
        if last and last.party == "company" and last.price <= self.payer_reservation:
            return last.price
        if last and last.party == "payer" and last.price >= self.company_floor:
            return last.price
        return None

    def add(self, party: str, price: float) -> Offer:
        if party not in {"company", "payer"}:
            raise ValueError("party must be 'company' or 'payer'")
        offer = Offer(round=len(self.offers) + 1, party=party, price=float(price))
        self.offers.append(offer)
        return offer

    def discount_pct(self, price: float) -> float:
        return 0.0 if self.list_price <= 0 else (self.list_price - price) / self.list_price * 100

    def payer_counter(self, concession: float = 0.4) -> float:
        """Payer's next offer: concedes toward the company floor each round.

        A real payer does not move to its reservation immediately; the geometric
        decay is the teaching point — patience is worth money.
        """
        zone = self.zopa
        if zone is None:
            return max(self.company_floor, self.payer_reservation)
        lo, hi = zone
        # Count only the payer's own moves: the company's offers must not
        # advance the payer's concession schedule.
        round_no = sum(1 for o in self.offers if o.party == "payer") + 1
        return lo + (hi - lo) * (1 - concession) ** round_no

    def status(self) -> str:
        last = self.last_offer
        if last is None:
            return "Not started"
        if self.agreed_price is not None:
            return "Agreement reached"
        if last.party == "company" and last.price > self.payer_reservation:
            return "Company offer above payer ceiling"
        if last.party == "payer" and last.price < self.company_floor:
            return "Payer offer below company floor"
        return "In negotiation"

    def score(self) -> dict[str, float]:
        """0-100 on outcome, speed and how much of the available zone was used."""
        zone = self.zopa
        agreed = self.agreed_price
        reached = 1.0 if agreed is not None else 0.0
        if zone is None or agreed is None:
            value = 0.0
        else:
            lo, hi = zone
            value = 0.0 if hi == lo else (agreed - lo) / (hi - lo)
        speed = 0.0
        if agreed is not None and self.offers:
            speed = 1.0 - min(len(self.offers), self.max_rounds) / self.max_rounds
        return {
            "value_captured": round(max(0.0, min(1.0, value)) * 100, 1),
            "speed": round(speed * 100, 1),
            "total": round(60 * max(0.0, min(1.0, value)) + 25 * speed + 15 * reached, 1),
        }


def build_obesity_model() -> tuple[list[Strategy], DistSpec]:
    """The teaching case used across the practice modules.

    Tirzepatide for obesity versus standard care, per patient, 10-year horizon.
    Every parameter is a range, not a point: that is the whole point of the PSA.
    """
    spec: DistSpec = {
        "annual_net_price": {"dist": "gamma", "mean": 1875, "sd": 320, "min": 400},
        "years_on_therapy": {"dist": "beta", "mean": 0.62, "sd": 0.09},
        "utility_gain": {"dist": "lognormal", "mean": 0.075, "sd": 0.022},
        "events_avoided": {"dist": "gamma", "mean": 0.055, "sd": 0.018, "min": 0},
        "event_cost": {"dist": "lognormal", "mean": 4200, "sd": 850},
        "horizon_years": {"dist": "fixed", "value": 10},
        "discount_rate": {"dist": "fixed", "value": 0.035},
        "standard_care_cost": {"dist": "gamma", "mean": 1450, "sd": 260, "min": 0},
    }

    def annuity(p: Mapping[str, np.ndarray]) -> np.ndarray:
        """Discount factor for a constant annual flow over the horizon."""
        r, t = p["discount_rate"], p["horizon_years"]
        return np.where(r == 0, t, (1 - (1 + r) ** -t) / np.where(r == 0, 1, r))

    def treated_years(p: Mapping[str, np.ndarray]) -> np.ndarray:
        """Discounted years actually on therapy = persistence x horizon."""
        return p["years_on_therapy"] * annuity(p)

    def drug_cost(p: Mapping[str, np.ndarray]) -> np.ndarray:
        return p["annual_net_price"] * treated_years(p)

    def std_cost(p: Mapping[str, np.ndarray]) -> np.ndarray:
        return p["standard_care_cost"] * annuity(p)

    strategies = [
        Strategy("Standard care", cost=std_cost, qaly=lambda p: np.zeros_like(p["horizon_years"])),
        Strategy(
            "Tirzepatide",
            cost=lambda p: drug_cost(p) + std_cost(p) - p["events_avoided"] * p["event_cost"] * annuity(p),
            qaly=lambda p: p["utility_gain"] * treated_years(p),
        ),
    ]
    return strategies, spec
