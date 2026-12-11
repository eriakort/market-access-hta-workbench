"""Integrated multi-market access portfolio scenario model.

This is transparent scenario arithmetic, not a launch forecast or a full budget-impact
model. Uptake is the target treated share of the accessible eligible population.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite
from typing import Sequence


@dataclass(frozen=True)
class MarketScenario:
    market: str
    currency: str
    launch_year: int
    covered_lives: int
    eligible_rate: float
    access_rate: float
    uptake_year_1: float
    uptake_year_3: float
    annual_list_price: float
    rebate_rate: float = 0.0
    annual_price_growth: float = 0.0
    annual_persistence: float = 0.85
    admin_cost_per_eligible: float = 0.0


def _rate(name: str, value: float) -> None:
    if isinstance(value, bool) or not isfinite(float(value)) or not 0 <= float(value) <= 1:
        raise ValueError(f"{name} must be between 0 and 1")


def _nonnegative(name: str, value: float) -> None:
    if isinstance(value, bool) or not isfinite(float(value)) or float(value) < 0:
        raise ValueError(f"{name} must be finite and non-negative")


def evaluate_portfolio(
    markets: Sequence[MarketScenario],
    horizon_years: int = 5,
    discount_rate: float = 0.03,
) -> dict:
    """Return annual cash flows, per-market totals and portfolio-level NPV."""
    if isinstance(horizon_years, bool) or not isinstance(horizon_years, int) or not 1 <= horizon_years <= 20:
        raise ValueError("horizon_years must be an integer from 1 to 20")
    _rate("discount_rate", discount_rate)
    if not markets:
        raise ValueError("at least one market scenario is required")
    names = [m.market.strip().casefold() for m in markets]
    if any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("market names must be non-empty and unique")

    annual_rows: list[dict] = []
    summaries: list[dict] = []
    for market in markets:
        if isinstance(market.launch_year, bool) or not isinstance(market.launch_year, int) or not 1 <= market.launch_year <= horizon_years:
            raise ValueError(f"{market.market}: launch_year must fall within the model horizon")
        if isinstance(market.covered_lives, bool) or not isinstance(market.covered_lives, int) or market.covered_lives < 0:
            raise ValueError(f"{market.market}: covered_lives must be a non-negative integer")
        for field in ("eligible_rate", "access_rate", "uptake_year_1", "uptake_year_3", "rebate_rate", "annual_persistence"):
            _rate(field, getattr(market, field))
        if market.uptake_year_3 < market.uptake_year_1:
            raise ValueError(f"{market.market}: year-3 uptake cannot be below year-1 uptake")
        for field in ("annual_list_price", "annual_price_growth", "admin_cost_per_eligible"):
            _nonnegative(field, getattr(market, field))
        if market.annual_price_growth > 1:
            raise ValueError("annual_price_growth cannot exceed 100%")

        eligible = market.covered_lives * market.eligible_rate
        accessible = eligible * market.access_rate
        previous_treated = 0.0
        market_rows = []
        for year in range(1, horizon_years + 1):
            if year < market.launch_year:
                target_uptake = 0.0
                treated = new_starts = retained = 0.0
                list_price = net_price = drug_spend = admin_cost = 0.0
            else:
                time_on_market = year - market.launch_year + 1
                ramp = min(1.0, (time_on_market - 1) / 2)
                target_uptake = market.uptake_year_1 + (market.uptake_year_3 - market.uptake_year_1) * ramp
                target_treated = accessible * target_uptake
                retained = previous_treated * market.annual_persistence
                new_starts = max(0.0, target_treated - retained)
                treated = min(accessible, retained + new_starts)
                list_price = market.annual_list_price * ((1 + market.annual_price_growth) ** (time_on_market - 1))
                net_price = list_price * (1 - market.rebate_rate)
                drug_spend = treated * net_price
                admin_cost = eligible * market.admin_cost_per_eligible
            payer_cost = drug_spend + admin_cost
            manufacturer_receipts = drug_spend
            discount_factor = 1 / ((1 + discount_rate) ** (year - 1))
            row = {
                "market": market.market, "currency": market.currency, "year": year,
                "launched": year >= market.launch_year, "eligible_patients": eligible,
                "accessible_patients": accessible, "uptake_target": target_uptake,
                "new_starts": new_starts, "retained_patients": retained, "treated_patients": treated,
                "list_price": list_price, "net_price": net_price, "drug_spend": drug_spend,
                "administration_cost": admin_cost, "payer_cost": payer_cost,
                "manufacturer_receipts_proxy": manufacturer_receipts,
                "discount_factor": discount_factor, "payer_cost_npv": payer_cost * discount_factor,
                "manufacturer_receipts_npv": manufacturer_receipts * discount_factor,
            }
            annual_rows.append(row)
            market_rows.append(row)
            previous_treated = treated

        summaries.append({
            "market": market.market, "currency": market.currency, "launch_year": market.launch_year,
            "eligible_patients": eligible, "accessible_patients": accessible,
            "treated_patients_final_year": market_rows[-1]["treated_patients"],
            "nominal_payer_cost": sum(r["payer_cost"] for r in market_rows),
            "payer_cost_npv": sum(r["payer_cost_npv"] for r in market_rows),
            "manufacturer_receipts_proxy": sum(r["manufacturer_receipts_proxy"] for r in market_rows),
            "manufacturer_receipts_npv": sum(r["manufacturer_receipts_npv"] for r in market_rows),
        })

    # Cross-currency totals are deliberately not summed. Each row remains in local currency.
    portfolio = {
        "markets": len(markets),
        "horizon_years": horizon_years,
        "discount_rate": discount_rate,
        "market_count_by_currency": {
            currency: sum(1 for m in markets if m.currency == currency)
            for currency in sorted({m.currency for m in markets})
        },
        "annual_cash_flows": annual_rows,
        "market_summaries": summaries,
        "interpretation": (
            "Scenario arithmetic only. Market values remain in local currencies and must not be summed "
            "across currencies without an explicit FX convention. Uptake is a target treated share; "
            "persistence applies to the prior treated cohort. Administration is charged per eligible patient "
            "per post-launch year. Manufacturer receipts are a drug-spend proxy, not net sales: fees, "
            "distribution, taxes, returns, gross-to-net deductions and contract-specific timing are excluded. "
            "No new-patient population growth, competition, capacity constraint, uncertainty or price-volume "
            "settlement lag is modelled."
        ),
    }
    return portfolio


def scenario_to_dict(scenario: MarketScenario) -> dict:
    """Return a JSON-serialisable input record."""
    return asdict(scenario)
