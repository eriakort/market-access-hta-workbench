"""Simplified country pricing rules for practice (see data/policy_quiz.csv for sources).

These are teaching models of the main rule in each system, not legal advice.
Each function says what it simplifies.
"""

# ---------- US: Medicare drug price negotiation (IRA) ----------
IRA_ELIGIBLE_AFTER = {"Small molecule": 7, "Biologic": 11}


def ira_ceiling_pct(years_since_approval):
    """Statutory ceiling as a share of non-federal AMP: 75% under 12 years, 65% for 12–16, 40% beyond 16."""
    if years_since_approval > 16:
        return 0.40
    if years_since_approval >= 12:
        return 0.65
    return 0.75


def ira_timeline(approval_year, kind):
    """Earliest selection year and earliest year a negotiated price applies (selection + 2).

    Simplification: ignores the orphan exclusion, small-biotech rules and spending thresholds.
    """
    first_selection = approval_year + IRA_ELIGIBLE_AFTER[kind]
    return first_selection, first_selection + 2


def ira_mfp_ceiling(non_famp, net_price, years_since_approval):
    """Ceiling = the lower of the current net price and the statutory % of non-FAMP.

    Simplification: uses today's non-FAMP; the statute indexes a reference-year non-FAMP to inflation.
    """
    pct = ira_ceiling_pct(years_since_approval)
    return min(net_price, pct * non_famp), pct


# ---------- Germany: AMNOG guardrails (GKV-FinStG 2022) ----------
AMNOG_CATEGORIES = ["Major", "Considerable", "Minor", "Non-quantifiable", "No added benefit", "Less benefit"]
MFG_CONFIDENTIAL_DISCOUNT = 0.09


def amnog_price_rule(category, comparator_annual_cost, comparator_patented):
    """Maximum annual therapy cost allowed by the guardrails, or None if a premium is negotiable.

    No added / less benefit: at least 10% below a patented comparator, otherwise not above it.
    Minor / non-quantifiable: not above a patented comparator; premium negotiable against a generic one.
    Considerable / major: premium negotiable (no guardrail cap).
    Simplification: ignores orphan rules, combination discounts and the AMNOG 2.0 reform under discussion.
    """
    if category not in AMNOG_CATEGORIES:
        raise ValueError(f"Unknown AMNOG category: {category}")
    if category in ("No added benefit", "Less benefit"):
        if comparator_patented:
            return 0.9 * comparator_annual_cost, "At least 10% below the patented comparator's annual therapy cost."
        return comparator_annual_cost, "Not above the comparator's annual therapy cost."
    if category in ("Minor", "Non-quantifiable"):
        if comparator_patented:
            return comparator_annual_cost, "Not above the patented comparator's annual therapy cost."
        return None, "Premium negotiable against a generic comparator (value-based)."
    return None, "Premium negotiable: the guardrails do not cap considerable or major added benefit."


def mfg_confidential(reimbursement_amount):
    """Confidential reimbursement price option (Medical Research Act): a further 9% discount."""
    return reimbursement_amount * (1 - MFG_CONFIDENTIAL_DISCOUNT)


# ---------- France: EU list-price guarantee ----------
ASMR_LEVELS = ["I", "II", "III", "IV", "V"]
EU4 = ["Germany", "Italy", "Spain", "UK"]


def fr_price_guarantee(asmr, eu4_prices_eur, made_in_france=False):
    """French list-price floor from the EU price guarantee, or None if not guaranteed.

    ASMR I–III: not below the lowest EU4 list price (the highest, if mainly produced in France,
    under the 2021 framework). ASMR IV–V: no guarantee (the 2026 framework allows openness for some
    ASMR IV products, case by case). Simplification: ignores the guarantee's conditions and duration.
    """
    if asmr not in ASMR_LEVELS:
        raise ValueError(f"Unknown ASMR level: {asmr}")
    prices = [p for p in eu4_prices_eur.values() if p is not None and p > 0]
    if asmr in ("I", "II", "III") and prices:
        return (max(prices) if made_in_france else min(prices))
    return None


# ---------- UK: VPAG / statutory scheme payments ----------
UK_SCHEMES = {
    "VPAG 2026 (14.5% + 1% investment programme)": 0.155,
    "Statutory scheme 2026 (24.3%)": 0.243,
}


def uk_net_revenue(list_price, confidential_discount, scheme_rate):
    """Net revenue per unit after a confidential NICE discount and the scheme payment on net sales."""
    net_sales = list_price * (1 - confidential_discount)
    payment = net_sales * scheme_rate
    return net_sales - payment, net_sales, payment
