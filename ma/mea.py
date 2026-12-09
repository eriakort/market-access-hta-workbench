"""Managed entry agreements: what each design costs the payer and earns the manufacturer.

Chronic therapy (annual price P, N patients for one year):
  discount         payer = N·P·(1−d)
  price-volume     payer = min(N, cap)·P + max(N−cap, 0)·P·(1−r)
  outcomes-based   responders pay the full year; non-responders are assessed after m months and the
                   company refunds a share of those months' cost.
One-time therapy (price P):
  upfront          paid in year 1
  annuity          P/Y a year for Y years, each paid only while the patient still responds
                   (annual failure probability f).
"""


def discount(n, price, d):
    return n * price * (1 - d)


def price_volume(n, price, cap, rebate):
    within = min(n, cap)
    above = max(n - cap, 0)
    return within * price + above * price * (1 - rebate)


def outcomes_based(n, price, response_rate, assess_months, refund_share):
    """Payer cost: responders a full year; non-responders the assessment period, less the refund."""
    non_resp_cost = price * assess_months / 12 * (1 - refund_share)
    return n * (response_rate * price + (1 - response_rate) * non_resp_cost)


def annuity_payments(price, years, annual_failure):
    """Expected payment in each year for one patient (year 1 first)."""
    return [price / years * (1 - annual_failure) ** k for k in range(years)]


def npv(cashflows, rate):
    return sum(cf / (1 + rate) ** k for k, cf in enumerate(cashflows))


def compare_chronic(n, price, d, cap, rebate, response_rate, assess_months, refund_share, admin_per_patient):
    """Rows for each chronic-therapy design: payer cost (incl. admin for outcomes deals) and company revenue."""
    list_cost = n * price
    rows = []
    for name, payer, revenue, admin in [
        ("List price (no agreement)", list_cost, list_cost, 0.0),
        ("Confidential discount", discount(n, price, d), discount(n, price, d), 0.0),
        ("Price-volume cap", price_volume(n, price, cap, rebate), price_volume(n, price, cap, rebate), 0.0),
        ("Outcomes-based (refund non-responders)",
         outcomes_based(n, price, response_rate, assess_months, refund_share),
         outcomes_based(n, price, response_rate, assess_months, refund_share), n * admin_per_patient),
    ]:
        rows.append({"Design": name, "Payer drug cost": payer, "Payer admin cost": admin,
                     "Payer total": payer + admin, "Company revenue": revenue,
                     "Effective price (% of list)": revenue / list_cost if list_cost else 0.0})
    return rows
