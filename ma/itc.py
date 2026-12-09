"""Anchored indirect treatment comparison (Bucher method) for ratio measures (HR, OR, RR).

A vs B through common comparator C:  ln(R_AB) = ln(R_AC) − ln(R_BC),  SE_AB = √(SE_AC² + SE_BC²).
Assumes the trials are similar enough for the relative effects to transfer (transitivity).
"""
import math

Z = 1.959963984540054


def se_from_ci(lower, upper):
    if not 0 < lower < upper:
        raise ValueError("need 0 < lower < upper")
    return (math.log(upper) - math.log(lower)) / (2 * Z)


def bucher(r_ac, ci_ac, r_bc, ci_bc):
    """Returns (ratio, lower, upper, p) for A vs B."""
    se = math.sqrt(se_from_ci(*ci_ac) ** 2 + se_from_ci(*ci_bc) ** 2)
    log_r = math.log(r_ac) - math.log(r_bc)
    p = math.erfc(abs(log_r / se) / math.sqrt(2))
    return math.exp(log_r), math.exp(log_r - Z * se), math.exp(log_r + Z * se), p
