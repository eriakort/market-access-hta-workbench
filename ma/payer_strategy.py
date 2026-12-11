"""Segment-level payer economics linking coverage, access, rebates and administration.

Inputs are explicit planning assumptions. Outputs are not forecasts or observed payer rates.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Sequence


@dataclass(frozen=True)
class PayerSegment:
    name: str
    lives_share: float
    eligible_rate: float
    access_rate: float
    gross_annual_price: float
    rebate_rate: float
    admin_cost_per_eligible: float = 0.0


def _bounded_rate(name: str, value: float) -> None:
    if isinstance(value, bool) or not isfinite(float(value)) or not 0 <= float(value) <= 1:
        raise ValueError(f"{name} must be between 0 and 1")


def evaluate_payer_portfolio(
    covered_lives: int,
    segments: Sequence[PayerSegment],
) -> dict:
    """Calculate eligible and treated lives, payer spend and net sales by segment."""
    if isinstance(covered_lives, bool) or not isinstance(covered_lives, int) or covered_lives < 0:
        raise ValueError("covered_lives must be a non-negative integer")
    if not segments:
        raise ValueError("at least one payer segment is required")
    names = [s.name.strip() for s in segments]
    if any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("segment names must be non-empty and unique")

    share_total = sum(float(s.lives_share) for s in segments)
    if share_total > 1.0000001:
        raise ValueError("payer segment lives shares must sum to 1 or less")

    rows = []
    for segment in segments:
        for field in ("lives_share", "eligible_rate", "access_rate", "rebate_rate"):
            _bounded_rate(field, getattr(segment, field))
        for field in ("gross_annual_price", "admin_cost_per_eligible"):
            value = getattr(segment, field)
            if isinstance(value, bool) or not isfinite(float(value)) or value < 0:
                raise ValueError(f"{field} must be finite and non-negative")
        segment_lives = covered_lives * segment.lives_share
        eligible = segment_lives * segment.eligible_rate
        treated = eligible * segment.access_rate
        net_price = segment.gross_annual_price * (1 - segment.rebate_rate)
        drug_spend = treated * net_price
        admin_cost = eligible * segment.admin_cost_per_eligible
        rows.append({
            "segment": segment.name,
            "covered_lives": segment_lives,
            "eligible_patients": eligible,
            "treated_patients": treated,
            "access_rate": 0.0 if eligible == 0 else treated / eligible,
            "gross_annual_price": segment.gross_annual_price,
            "rebate_rate": segment.rebate_rate,
            "net_price": net_price,
            "drug_spend": drug_spend,
            "administrative_cost": admin_cost,
            "payer_cost": drug_spend + admin_cost,
            "manufacturer_net_sales_proxy": drug_spend,
        })

    eligible_total = sum(row["eligible_patients"] for row in rows)
    treated_total = sum(row["treated_patients"] for row in rows)
    payer_cost = sum(row["payer_cost"] for row in rows)
    drug_spend = sum(row["drug_spend"] for row in rows)
    admin_cost = sum(row["administrative_cost"] for row in rows)
    return {
        "segments": rows,
        "totals": {
            "covered_lives": covered_lives,
            "eligible_patients": eligible_total,
            "treated_patients": treated_total,
            "weighted_access_rate": 0.0 if eligible_total == 0 else treated_total / eligible_total,
            "drug_spend": drug_spend,
            "administrative_cost": admin_cost,
            "payer_cost": payer_cost,
            "pmpm": 0.0 if covered_lives == 0 else payer_cost / covered_lives / 12,
            "manufacturer_net_sales_proxy": drug_spend,
        },
        "interpretation": (
            "Scenario arithmetic only. Eligibility, access, rebates and administration are user assumptions. "
            "The manufacturer net-sales proxy excludes fees, distribution, taxes, returns and other gross-to-net items."
        ),
    }
