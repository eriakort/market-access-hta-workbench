"""Payer negotiation game: a national payer and an obesity medicine (illustrative numbers).

You trade four issues: discount, eligible population, an annual budget cap and an outcomes
condition. The payer accepts only if the ICER is at or below its (hidden) threshold AND its
annual spend is within its (hidden) budget. Your score is your revenue relative to the best
deal the payer would have accepted.

All parameters are invented case assumptions, chosen to make the trade-offs visible.
"""
from itertools import product

LIST_PRICE = 3000.0          # £ per patient-year
UPTAKE = 0.30                # share of eligible patients treated in year 1
POPULATIONS = {              # eligible patients, QALY gain and cost offsets per treated patient-year
    "Broad (BMI ≥30 + comorbidity)": {"eligible": 400_000, "qaly": 0.060, "offset": 300.0},
    "Restricted (BMI ≥35 + comorbidity)": {"eligible": 150_000, "qaly": 0.080, "offset": 500.0},
    "Narrow (BMI ≥40 + comorbidity)": {"eligible": 60_000, "qaly": 0.100, "offset": 700.0},
}
CAPS = {"No cap": None, "£100m": 100e6, "£150m": 150e6, "£200m": 200e6}
OUTCOMES = {
    "None": {"cost_factor": 1.0, "qaly_factor": 1.0, "payer_admin": 0.0},
    "Stopping rule (<5% weight loss at 6 months)": {"cost_factor": 0.85, "qaly_factor": 0.95, "payer_admin": 20.0},
    "Refund for non-responders": {"cost_factor": 0.85, "qaly_factor": 1.0, "payer_admin": 40.0},
}
PAYER = {"threshold": 30000.0, "budget": 150e6}   # hidden from the player until the end
MAX_ROUNDS = 5


def evaluate(discount, population, cap, outcome, payer=PAYER):
    """Payer view and company revenue for one offer."""
    pop = POPULATIONS[population]
    out = OUTCOMES[outcome]
    patients = pop["eligible"] * UPTAKE
    net_price = LIST_PRICE * (1 - discount)
    drug_cost_pp = net_price * out["cost_factor"]
    icer = (drug_cost_pp + out["payer_admin"] - pop["offset"]) / (pop["qaly"] * out["qaly_factor"])
    uncapped_spend = patients * (drug_cost_pp + out["payer_admin"])
    cap_value = CAPS[cap]
    spend = uncapped_spend if cap_value is None else min(uncapped_spend, cap_value)
    revenue = patients * drug_cost_pp
    if cap_value is not None and uncapped_spend > cap_value:
        revenue -= uncapped_spend - cap_value   # company rebates spend above the cap
    icer_ok = icer <= payer["threshold"]
    budget_ok = spend <= payer["budget"]
    return {"patients": patients, "icer": icer, "spend": spend, "revenue": max(revenue, 0.0),
            "icer_ok": icer_ok, "budget_ok": budget_ok, "accepted": icer_ok and budget_ok}


def payer_reply(result, payer=PAYER):
    """What the payer says back: direction and rough size, never the hidden numbers."""
    if result["accepted"]:
        return "We can accept this offer."
    msgs = []
    if not result["icer_ok"]:
        gap = result["icer"] / payer["threshold"] - 1
        size = "slightly" if gap < 0.1 else "well" if gap < 0.4 else "far"
        msgs.append(f"Cost-effectiveness is {size} above what our committee can accept.")
    if not result["budget_ok"]:
        gap = result["spend"] / payer["budget"] - 1
        size = "slightly" if gap < 0.1 else "well" if gap < 0.4 else "far"
        msgs.append(f"Year-one spend is {size} above our budget for this area.")
    return " ".join(msgs)


def best_deal(payer=PAYER):
    """The acceptable offer that maximises company revenue (grid search over 1% discount steps)."""
    best = None
    for d, pop, cap, out in product(range(0, 81), POPULATIONS, CAPS, OUTCOMES):
        r = evaluate(d / 100, pop, cap, out, payer)
        if r["accepted"] and (best is None or r["revenue"] > best[1]["revenue"]):
            best = ((d / 100, pop, cap, out), r)
    return best
