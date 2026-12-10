"""US gross-to-net: from list price (WAC) to the average net price across channels.

Simplifications: AMP is treated as equal to WAC; the 340B discount is approximated by the Medicaid
unit rebate; inflation rebates are entered as a single percentage.
"""
import math

CHANNELS = ["Commercial", "Medicare Part D", "Medicaid", "340B", "Cash / other"]
MEDICAID_BASIC_MIN = 0.231  # brand drugs: the greater of 23.1% of AMP or the best-price difference


def _rate(name, value):
    """Return a finite rate in [0, 1], rejecting invalid model inputs."""
    try:
        rate = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number between 0 and 1") from None
    if not math.isfinite(rate) or not 0 <= rate <= 1:
        raise ValueError(f"{name} must be a finite number between 0 and 1")
    return rate


def part_d_mdp_rate(share_catastrophic):
    """Blended Manufacturer Discount Program rate: 10% before, 20% in catastrophic coverage."""
    share_catastrophic = _rate("share_catastrophic", share_catastrophic)
    return 0.10 * (1 - share_catastrophic) + 0.20 * share_catastrophic


def medicaid_rebate(best_price_discount, inflation_rebate):
    """Basic rebate (max of 23.1% and the best-price discount) plus the inflation component.

    Since 2024 there is no cap at 100% of AMP.
    """
    best_price_discount = _rate("best_price_discount", best_price_discount)
    inflation_rebate = _rate("inflation_rebate", inflation_rebate)
    return max(MEDICAID_BASIC_MIN, best_price_discount) + inflation_rebate


def channel_net(wac, mix, commercial_rebate, copay_support, part_d_rebate, share_catastrophic,
                best_price_discount, inflation_rebate, fees):
    """Net price per unit by channel and the mix-weighted average, plus waterfall components.

    mix: {channel: share}, shares sum to 1. All rates are fractions of WAC.
    """
    try:
        wac = float(wac)
    except (TypeError, ValueError):
        raise ValueError("WAC must be a positive finite number") from None
    if not math.isfinite(wac) or wac <= 0:
        raise ValueError("WAC must be a positive finite number")
    if not isinstance(mix, dict) or not mix:
        raise ValueError("channel mix must be a non-empty mapping")
    unknown = set(mix) - set(CHANNELS)
    if unknown:
        raise ValueError(f"unknown channel(s): {', '.join(sorted(unknown))}")
    checked_mix = {ch: _rate(f"{ch} share", share) for ch, share in mix.items()}
    total = sum(checked_mix.values())
    if abs(total - 1) > 1e-6:
        raise ValueError(f"channel mix must sum to 100% (got {total:.0%})")

    commercial_rebate = _rate("commercial_rebate", commercial_rebate)
    copay_support = _rate("copay_support", copay_support)
    part_d_rebate = _rate("part_d_rebate", part_d_rebate)
    share_catastrophic = _rate("share_catastrophic", share_catastrophic)
    best_price_discount = _rate("best_price_discount", best_price_discount)
    inflation_rebate = _rate("inflation_rebate", inflation_rebate)
    fees = _rate("fees", fees)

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
            waterfall[k] = waterfall.get(k, 0.0) + checked_mix.get(ch, 0.0) * wac * v
    weighted = sum(checked_mix.get(ch, 0.0) * per_channel[ch] for ch in CHANNELS)
    return per_channel, weighted, waterfall
