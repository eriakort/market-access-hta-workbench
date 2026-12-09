"""Patient-based launch forecast (the standard consultancy and brand-planning model).

Patients(t) = population × prevalence × diagnosed × drug-treated × eligible × share(t)
Revenue(t)  = patients(t) × persistence × net price(t)
share(t) rises to peak share along an uptake curve, then erodes after loss of exclusivity.
"""
import pandas as pd

UPTAKE_SHAPES = {"Slow (specialist-led)": 2.0, "Medium": 1.3, "Fast (high unmet need)": 0.8}


def uptake_fraction(year, years_to_peak, exponent):
    """Fraction of peak share reached in launch year `year` (1-based): (t / T)^a, capped at 1."""
    if years_to_peak <= 0:
        return 1.0
    return min(1.0, (year / years_to_peak) ** exponent)


def forecast(population, prevalence, diagnosed, treated, eligible, peak_share, years_to_peak,
             uptake_exponent, net_price, price_change, persistence, horizon, loe_year=None,
             loe_erosion=0.6, population_growth=0.0):
    """Year-by-year forecast. Rates are fractions (0–1); price_change is per year (e.g. -0.02).

    After the loss-of-exclusivity year, the brand keeps (1 - loe_erosion) of its share each year.
    """
    rows = []
    for t in range(1, horizon + 1):
        pop = population * (1 + population_growth) ** (t - 1)
        funnel = pop * prevalence * diagnosed * treated * eligible
        share = peak_share * uptake_fraction(t, years_to_peak, uptake_exponent)
        if loe_year is not None and t > loe_year:
            share *= (1 - loe_erosion) ** (t - loe_year)
        patients = funnel * share
        price = net_price * (1 + price_change) ** (t - 1)
        revenue = patients * persistence * price
        rows.append({"Year": t, "Addressable patients": funnel, "Share": share, "Patients treated": patients,
                     "Net price": price, "Revenue": revenue})
    return pd.DataFrame(rows)


def quick_peak(population, prevalence, diagnosed, treated, eligible, peak_share, persistence, net_price):
    """The interview 'mental maths' check: peak revenue with no uptake curve or price change."""
    return population * prevalence * diagnosed * treated * eligible * peak_share * persistence * net_price


def tornado(base, swing=0.2):
    """Change in quick_peak when each driver moves ±swing (rates capped at 1). Sorted by impact."""
    base_value = quick_peak(**base)
    rows = []
    for k, v in base.items():
        hi = v * (1 + swing)
        if k != "population" and k != "net_price":
            hi = min(hi, 1.0)
        lo = v * (1 - swing)
        rows.append({"Driver": k, "Low": quick_peak(**{**base, k: lo}) - base_value,
                     "High": quick_peak(**{**base, k: hi}) - base_value})
    out = pd.DataFrame(rows)
    out["Range"] = out["High"] - out["Low"]
    return out.sort_values("Range", ascending=False).reset_index(drop=True)
