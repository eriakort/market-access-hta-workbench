"""US gross-to-net: from list price (WAC) to the average net price across channels.

Simplifications: AMP is treated as equal to WAC; the 340B discount is approximated by the Medicaid
unit rebate; inflation rebates are entered as a single percentage.
"""

CHANNELS = ["Commercial", "Medicare Part D", "Medicaid", "340B", "Cash / other"]
MEDICAID_BASIC_MIN = 0.231  # brand drugs: the greater of 23.1% of AMP or the best-price difference


def part_d_mdp_rate(share_catastrophic):
    """Blended Manufacturer Discount Program rate: 10% before, 20% in catastrophic coverage."""
    return 0.10 * (1 - share_catastrophic) + 0.20 * share_catastrophic


def medicaid_rebate(best_price_discount, inflation_rebate):
    """Basic rebate (max of 23.1% and the best-price discount) plus the inflation component.

    Since 2024 there is no cap at 100% of AMP.
    """
    return max(MEDICAID_BASIC_MIN, best_price_discount) + inflation_rebate


def channel_net(wac, mix, commercial_rebate, copay_support, part_d_rebate, share_catastrophic,
                best_price_discount, inflation_rebate, fees):
    """Net price per unit by channel and the mix-weighted average, plus the waterfall components.

    mix: {channel: share}, shares sum to 1. All rates are fractions of WAC.
    """
    total = sum(mix.values())
    if abs(total - 1) > 1e-6:
        raise ValueError(f"channel mix must sum to 100% (got {total:.0%})")
    mcd = medicaid_rebate(best_price_discount, inflation_rebate)
    deductions = {
        "Commercial": {"Commercial rebates": commercial_rebate, "Copay support": copay_support},
        "Medicare Part D": {"Part D rebates": part_d_rebate, "Part D manufacturer discount": part_d_mdp_rate(share_catastrophic)},
        "Medicaid": {"Medicaid rebates": mcd},
        "340B": {"340B discount": mcd},
        "Cash / other": {},
    }
    per_channel, waterfall = {}, {}
    for ch in CHANNELS:
        d = dict(deductions[ch])
        d["Distribution fees"] = fees
        per_channel[ch] = wac * (1 - sum(d.values()))
        for k, v in d.items():
            waterfall[k] = waterfall.get(k, 0.0) + mix.get(ch, 0.0) * wac * v
    weighted = sum(mix.get(ch, 0.0) * per_channel[ch] for ch in CHANNELS)
    return per_channel, weighted, waterfall
