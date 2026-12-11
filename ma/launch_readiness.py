"""Integrated launch-readiness scoring and market sequencing.

All rates and scores are editable planning assumptions. Outputs are decision support,
not forecasts or legal/regulatory advice.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

FACTORS = {
    "regulatory": 0.25,
    "hta_evidence": 0.20,
    "payer_coverage": 0.15,
    "supply": 0.15,
    "field_execution": 0.10,
    "medical_support": 0.10,
    "data_infrastructure": 0.05,
}


@dataclass(frozen=True)
class LaunchInputs:
    market: str
    eligible_patients: int
    covered_lives: int
    uptake: tuple[float, float, float]
    list_price: float
    discount: float
    access_rate: float
    persistence: float
    annual_capacity: int
    erp_erosion: float
    budget_headroom: float
    regulatory: float
    hta_evidence: float
    payer_coverage: float
    supply: float
    field_execution: float
    medical_support: float
    data_infrastructure: float


def _rate(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1.")
    return float(value)


def evaluate_market(x: LaunchInputs) -> dict:
    """Score readiness and calculate an access-adjusted 3-year launch envelope."""
    if not x.market.strip():
        raise ValueError("Market is required.")
    for name in ("eligible_patients", "covered_lives", "annual_capacity"):
        value = getattr(x, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer.")
    for name in ("list_price", "budget_headroom"):
        value = getattr(x, name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ValueError(f"{name} must be non-negative.")
    if len(x.uptake) != 3:
        raise ValueError("Exactly three annual uptake assumptions are required.")
    uptake = tuple(_rate(f"uptake[{i}]", v) for i, v in enumerate(x.uptake))
    for a, b in zip(uptake, uptake[1:]):
        if b < a:
            raise ValueError("Uptake must be non-decreasing across the three years.")
    discount = _rate("discount", x.discount)
    access = _rate("access_rate", x.access_rate)
    persistence = _rate("persistence", x.persistence)
    erosion = _rate("erp_erosion", x.erp_erosion)
    scores = {name: _rate(name, getattr(x, name)) for name in FACTORS}
    readiness = sum(scores[name] * weight for name, weight in FACTORS.items()) * 100
    net_price = x.list_price * (1 - discount) * (1 - erosion)
    effective_access = access * persistence
    rows = []
    for year, share in enumerate(uptake, 1):
        demand = x.eligible_patients * share * effective_access
        patients = min(demand, x.annual_capacity)
        spend = patients * net_price
        pmpm = spend / x.covered_lives / 12 if x.covered_lives else None
        rows.append({
            "year": year, "uptake": share, "demand_patients": demand,
            "treated_patients": patients, "capacity_shortfall": max(0, demand - patients),
            "net_price": net_price, "budget_impact": spend, "pmpm": pmpm,
        })
    year1 = rows[0]
    flags = []
    if scores["regulatory"] < 1:
        flags.append("Regulatory authorisation / local launch permission is not confirmed.")
    if scores["hta_evidence"] < 0.7:
        flags.append("HTA evidence package is below the 70% planning threshold.")
    if scores["payer_coverage"] < 0.6:
        flags.append("Payer coverage position is not sufficiently established.")
    if year1["capacity_shortfall"] > 0:
        flags.append("Year-one demand exceeds available supply capacity.")
    if x.budget_headroom and year1["budget_impact"] > x.budget_headroom:
        flags.append("Year-one gross budget impact exceeds the stated payer headroom.")
    if x.budget_headroom == 0:
        flags.append("No payer budget headroom was entered; affordability cannot be cleared.")
    hard_stop = scores["regulatory"] < 1 or year1["capacity_shortfall"] > 0
    if hard_stop:
        decision = "Hold"
    elif readiness >= 80 and not flags:
        decision = "Go"
    else:
        decision = "Conditional go"
    return {
        "market": x.market, "readiness_score": readiness, "decision": decision,
        "weighted_access": effective_access, "net_price": net_price,
        "years": rows, "flags": flags, "factor_scores": scores,
    }


def rank_launch_sequence(results: Sequence[Mapping]) -> list[dict]:
    """Rank ready markets while penalising ERP exposure and unresolved readiness risk."""
    ranked = []
    for result in results:
        score = float(result["readiness_score"])
        year1 = result["years"][0]
        demand_signal = min(10.0, year1["demand_patients"] / 1000)
        risk_penalty = min(20.0, len(result["flags"]) * 5.0)
        priority = max(0.0, min(100.0, score + demand_signal - risk_penalty))
        ranked.append({
            "market": result["market"], "priority_score": priority,
            "readiness_score": score, "decision": result["decision"],
            "year1_patients": year1["treated_patients"],
            "year1_budget_impact": year1["budget_impact"],
            "risk_flags": len(result["flags"]),
        })
    return sorted(ranked, key=lambda row: (-row["priority_score"], row["market"]))
