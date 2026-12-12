"""Non-parametric Aalen-Johansen competing-risks estimation."""
from dataclasses import dataclass
from typing import Sequence
import numpy as np

@dataclass(frozen=True)
class CompetingRisksResult:
    times: np.ndarray
    survival: np.ndarray
    cumulative_incidence: dict
    at_risk: np.ndarray
    events_by_cause: dict
    causes: tuple

    def at(self, evaluation_times: Sequence[float]) -> dict:
        requested = np.asarray(evaluation_times, dtype=float)
        if requested.ndim != 1 or not np.isfinite(requested).all() or (requested < 0).any():
            raise ValueError("evaluation times must be finite and non-negative")
        idx = np.searchsorted(self.times, requested, side="right") - 1
        valid = idx >= 0
        survival = np.ones(len(requested))
        survival[valid] = self.survival[idx[valid]]
        cif = {}
        for cause, values in self.cumulative_incidence.items():
            out = np.zeros(len(requested))
            out[valid] = values[idx[valid]]
            cif[cause] = out
        return {"times": requested, "survival": survival, "cumulative_incidence": cif}

def _validate(times, event_types):
    t, raw = np.asarray(times, dtype=float), np.asarray(event_types)
    if t.ndim != 1 or raw.ndim != 1 or len(t) != len(raw) or len(t) < 2:
        raise ValueError("provide at least two paired follow-up times and event codes")
    if not np.isfinite(t).all() or (t <= 0).any():
        raise ValueError("follow-up times must be finite and positive")
    try:
        numeric = raw.astype(float)
    except (TypeError, ValueError):
        raise ValueError("event codes must be integers; 0 means censored")
    if not np.isfinite(numeric).all() or not np.equal(numeric, np.floor(numeric)).all():
        raise ValueError("event codes must be integers; 0 means censored")
    e = numeric.astype(int)
    if (e < 0).any() or not np.any(e > 0):
        raise ValueError("codes must be non-negative and include an observed event")
    return t, e

def fit_competing_risks(times: Sequence[float], event_types: Sequence[int]) -> CompetingRisksResult:
    """Estimate cause-specific cumulative incidence with Aalen-Johansen."""
    t, e = _validate(times, event_types)
    causes = tuple(int(x) for x in np.unique(e[e > 0]))
    event_times = np.unique(t[e > 0])
    survival = np.empty(len(event_times))
    risk_sizes = np.empty(len(event_times), dtype=int)
    events = {c: np.zeros(len(event_times), dtype=int) for c in causes}
    cif = {c: np.zeros(len(event_times)) for c in causes}
    s, f = 1.0, {c: 0.0 for c in causes}
    for i, time in enumerate(event_times):
        risk = int(np.sum(t >= time))
        counts = {c: int(np.sum((t == time) & (e == c))) for c in causes}
        total = sum(counts.values())
        if risk <= 0 or total > risk:
            raise ValueError("invalid risk set")
        risk_sizes[i] = risk
        for c in causes:
            events[c][i] = counts[c]
            f[c] += s * counts[c] / risk
            cif[c][i] = f[c]
        s *= 1.0 - total / risk
        survival[i] = s
    if not np.allclose(survival + sum(cif.values()), 1.0, atol=1e-10):
        raise ArithmeticError("probability conservation failed")
    return CompetingRisksResult(event_times, survival, cif, risk_sizes, events, causes)

@dataclass(frozen=True)
class CompetingRisksBootstrap:
    evaluation_times: np.ndarray
    point_estimates: dict
    lower: dict
    upper: dict
    accepted_draws: int
    requested_draws: int
    seed: int

def bootstrap_cumulative_incidence(times, event_types, evaluation_times, *, draws=1000, seed=2026, confidence=0.95):
    """Patient-level bootstrap percentile intervals for CIFs at fixed times."""
    t, e = _validate(times, event_types)
    grid = np.asarray(evaluation_times, dtype=float)
    if grid.ndim != 1 or len(grid) == 0 or not np.isfinite(grid).all() or (grid < 0).any() or np.any(np.diff(grid) < 0):
        raise ValueError("evaluation times must be a non-empty sorted non-negative vector")
    if isinstance(draws, bool) or int(draws) != draws or not 100 <= draws <= 10000:
        raise ValueError("draws must be an integer from 100 to 10,000")
    if isinstance(seed, bool) or int(seed) != seed or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an integer from 0 to 4,294,967,295")
    if not np.isfinite(confidence) or not 0.5 < confidence < 1:
        raise ValueError("confidence must be between 0.5 and 1")
    point = fit_competing_risks(t, e).at(grid)["cumulative_incidence"]
    rng = np.random.default_rng(int(seed))
    samples = {c: [] for c in point}
    for _ in range(int(draws)):
        ix = rng.integers(0, len(t), size=len(t))
        try:
            estimate = fit_competing_risks(t[ix], e[ix]).at(grid)["cumulative_incidence"]
        except ValueError:
            continue
        for c in samples:
            samples[c].append(estimate.get(c, np.zeros(len(grid))))
    alpha = (1-confidence)/2
    lower, upper = {}, {}
    accepted = min((len(v) for v in samples.values()), default=0)
    if accepted < max(50, int(draws*0.5)):
        raise ValueError("too few valid bootstrap samples; inspect event frequency")
    for c, values in samples.items():
        matrix = np.asarray(values)
        lower[c] = np.quantile(matrix, alpha, axis=0)
        upper[c] = np.quantile(matrix, 1-alpha, axis=0)
    return CompetingRisksBootstrap(grid, point, lower, upper, accepted, int(draws), int(seed))
