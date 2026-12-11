"""Multi-year managed-entry agreement portfolio simulation.

All rates and contract terms are explicit scenario assumptions, not observed outcomes.
"""
from __future__ import annotations

from math import isfinite


def _rate(name: str, value: float) -> None:
    if isinstance(value, bool) or not isfinite(float(value)) or not 0 <= float(value) <= 1:
        raise ValueError(f"{name} must be between 0 and 1")


def simulate_chronic_contracts(
    patients: int,
    annual_price: float,
    years: int,
    annual_persistence: float,
    annual_price_growth: float,
    discount_rate: float,
    confidential_discount: float,
    volume_cap: int,
    above_cap_rebate: float,
    response_rate: float,
    assessment_months: int,
    nonresponse_refund: float,
    admin_cost_per_patient: float,
) -> dict:
    """Compare four contracts over a persistent cohort and report annual and NPV views."""
    if isinstance(patients, bool) or not isinstance(patients, int) or patients < 0:
        raise ValueError("patients must be a non-negative integer")
    if isinstance(years, bool) or not isinstance(years, int) or not 1 <= years <= 20:
        raise ValueError("years must be an integer between 1 and 20")
    if isinstance(volume_cap, bool) or not isinstance(volume_cap, int) or volume_cap < 0:
        raise ValueError("volume_cap must be a non-negative integer")
    for name, value in (
        ("annual_price", annual_price), ("annual_price_growth", annual_price_growth),
        ("admin_cost_per_patient", admin_cost_per_patient),
    ):
        if isinstance(value, bool) or not isfinite(float(value)) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative")
    for name, value in (
        ("annual_persistence", annual_persistence), ("discount_rate", discount_rate),
        ("confidential_discount", confidential_discount), ("above_cap_rebate", above_cap_rebate),
        ("response_rate", response_rate), ("nonresponse_refund", nonresponse_refund),
    ):
        _rate(name, value)
    if isinstance(assessment_months, bool) or not isinstance(assessment_months, int) or not 1 <= assessment_months <= 12:
        raise ValueError("assessment_months must be an integer from 1 to 12")

    contracts = {
        "List price": {"payer": [], "admin": [], "revenue": []},
        "Confidential discount": {"payer": [], "admin": [], "revenue": []},
        "Price-volume cap": {"payer": [], "admin": [], "revenue": []},
        "Outcomes-based agreement": {"payer": [], "admin": [], "revenue": []},
    }
    annual_rows = []
    for year in range(years):
        cohort = patients * annual_persistence ** year
        price = annual_price * (1 + annual_price_growth) ** year
        list_spend = cohort * price
        discounted = list_spend * (1 - confidential_discount)
        cap_full_price = min(cohort, volume_cap) * price
        cap_rebated = max(cohort - volume_cap, 0) * price * (1 - above_cap_rebate)
        cap_spend = cap_full_price + cap_rebated
        outcomes_drug = cohort * (
            response_rate * price
            + (1 - response_rate) * price * assessment_months / 12 * (1 - nonresponse_refund)
        )
        outcomes_admin = cohort * admin_cost_per_patient
        values = {
            "List price": (list_spend, 0.0, list_spend),
            "Confidential discount": (discounted, 0.0, discounted),
            "Price-volume cap": (cap_spend, 0.0, cap_spend),
            "Outcomes-based agreement": (outcomes_drug, outcomes_admin, outcomes_drug),
        }
        row = {"year": year + 1, "persistent_patients": cohort, "annual_list_price": price}
        for name, (payer_drug, admin, revenue) in values.items():
            payer_total = payer_drug + admin
            contracts[name]["payer"].append(payer_total)
            contracts[name]["admin"].append(admin)
            contracts[name]["revenue"].append(revenue)
            row[f"{name} payer_total"] = payer_total
            row[f"{name} company_revenue"] = revenue
        annual_rows.append(row)

    summaries = []
    for name, flows in contracts.items():
        payer_npv = sum(value / (1 + discount_rate) ** year for year, value in enumerate(flows["payer"]))
        revenue_npv = sum(value / (1 + discount_rate) ** year for year, value in enumerate(flows["revenue"]))
        summaries.append({
            "contract": name,
            "payer_nominal_total": sum(flows["payer"]),
            "payer_npv": payer_npv,
            "company_nominal_revenue": sum(flows["revenue"]),
            "company_revenue_npv": revenue_npv,
            "payer_admin_total": sum(flows["admin"]),
            "effective_payer_cost_per_persistent_patient": (
                sum(flows["payer"]) / sum(row["persistent_patients"] for row in annual_rows)
                if sum(row["persistent_patients"] for row in annual_rows) else 0.0
            ),
        })
    return {
        "annual": annual_rows,
        "contracts": summaries,
        "assumptions": {
            "patients": patients, "years": years, "annual_persistence": annual_persistence,
            "annual_price_growth": annual_price_growth, "discount_rate": discount_rate,
            "response_rate": response_rate, "assessment_months": assessment_months,
            "nonresponse_refund": nonresponse_refund,
        },
        "interpretation": (
            "Scenario model only. Cohort persistence, price growth, response and contract terms are assumptions. "
            "The model excludes taxes, distribution, rebates outside the stated contract, competing products, "
            "new patient starts, uncertainty and operational implementation costs beyond the stated admin input. "
            "Payer NPV and company revenue NPV are not a full budget-impact or gross-to-net forecast."
        ),
    }
