import math
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT, navigate  # noqa: E402

from ma import critique as cq  # noqa: E402
from ma import gtn, itc, mea  # noqa: E402
from ma import negotiation as ng  # noqa: E402

APP = str(REPO_ROOT / "app.py")


# ---------- Agreements ----------
def test_chronic_designs_by_hand():
    assert mea.discount(1000, 3000, 0.25) == 2_250_000
    # 30 at full price + 10 above the cap at 40% of price
    assert mea.price_volume(40, 3000, 30, 0.6) == 30 * 3000 + 10 * 1200
    assert mea.price_volume(20, 3000, 30, 0.6) == 60_000
    # 60% responders pay 3000; non-responders 6 months = 1500, fully refunded
    assert mea.outcomes_based(100, 3000, 0.6, 6, 1.0) == pytest.approx(180_000)
    assert mea.outcomes_based(100, 3000, 0.6, 6, 0.0) == pytest.approx(240_000)


def test_compare_chronic_admin_only_on_outcomes_deal():
    rows = mea.compare_chronic(100, 3000, 0.25, 80, 0.6, 0.6, 6, 1.0, 40)
    assert [r["Payer admin cost"] for r in rows] == [0, 0, 0, 4000]
    assert rows[0]["Effective price (% of list)"] == 1.0


def test_annuity_and_npv():
    pay = mea.annuity_payments(2_000_000, 5, 0.0)
    assert pay == [400_000] * 5
    pay = mea.annuity_payments(2_000_000, 5, 0.05)
    assert pay[1] == pytest.approx(380_000)
    assert mea.npv([100, 110], 0.10) == pytest.approx(200)


# ---------- US gross-to-net ----------
def test_mdp_and_medicaid_rates():
    assert gtn.part_d_mdp_rate(0) == pytest.approx(0.10)
    assert gtn.part_d_mdp_rate(1) == pytest.approx(0.20)
    assert gtn.medicaid_rebate(0.10, 0.0) == pytest.approx(0.231)      # 23.1% minimum applies
    assert gtn.medicaid_rebate(0.35, 0.05) == pytest.approx(0.40)      # best price + inflation


def test_channel_net_by_hand():
    mix = {"Commercial": 1.0}
    per, net, wf = gtn.channel_net(1000, mix, 0.30, 0.05, 0.3, 0.5, 0.3, 0.0, 0.02)
    assert per["Commercial"] == pytest.approx(630)
    assert net == pytest.approx(630)
    assert sum(wf.values()) == pytest.approx(370)


def test_channel_mix_must_sum_to_one():
    with pytest.raises(ValueError):
        gtn.channel_net(1000, {"Commercial": 0.5}, 0.3, 0, 0.3, 0.5, 0.3, 0, 0.02)


@pytest.mark.parametrize("wac", [0, -1, float("inf"), float("nan")])
def test_channel_net_rejects_nonpositive_or_nonfinite_wac(wac):
    with pytest.raises(ValueError, match="WAC"):
        gtn.channel_net(wac, {"Commercial": 1.0}, 0.3, 0.05, 0.3, 0.5, 0.3, 0.0, 0.02)


@pytest.mark.parametrize("rate", [-0.01, 1.01, float("inf"), float("nan")])
def test_channel_net_rejects_invalid_deduction_rates(rate):
    with pytest.raises(ValueError):
        gtn.channel_net(1000, {"Commercial": 1.0}, rate, 0.05, 0.3, 0.5, 0.3, 0.0, 0.02)


@pytest.mark.parametrize("mix", [
    {"Commercial": -0.1, "Cash / other": 1.1},
    {"Commercial": float("nan"), "Cash / other": 1.0},
    {"Unknown channel": 1.0},
    {},
])
def test_channel_net_rejects_invalid_channel_mix(mix):
    with pytest.raises(ValueError):
        gtn.channel_net(1000, mix, 0.3, 0.05, 0.3, 0.5, 0.3, 0.0, 0.02)


def test_full_channel_waterfall_reconciles_to_weighted_net_price():
    mix = {"Commercial": 0.35, "Medicare Part D": 0.30, "Medicaid": 0.15,
           "340B": 0.10, "Cash / other": 0.10}
    _, net, waterfall = gtn.channel_net(18000, mix, 0.35, 0.04, 0.25, 0.4,
                                        0.3, 0.05, 0.03)
    assert sum(waterfall.values()) == pytest.approx(18000 - net)
    assert 0 < net < 18000



# ---------- Indirect comparison ----------
def test_bucher_by_hand():
    r, lo, hi, p = itc.bucher(0.70, (0.55, 0.89), 0.85, (0.70, 1.03))
    assert r == pytest.approx(0.70 / 0.85)
    se = math.sqrt((math.log(0.89 / 0.55) / (2 * itc.Z)) ** 2 + (math.log(1.03 / 0.70) / (2 * itc.Z)) ** 2)
    assert lo == pytest.approx(math.exp(math.log(r) - itc.Z * se))
    assert hi == pytest.approx(math.exp(math.log(r) + itc.Z * se))
    assert p == pytest.approx(0.2175, abs=1e-3)


def test_bucher_identical_effects_give_ratio_one():
    r, lo, hi, p = itc.bucher(0.8, (0.6, 1.0), 0.8, (0.6, 1.0))
    assert r == pytest.approx(1.0) and p == pytest.approx(1.0) and lo < 1 < hi


def test_se_from_ci_rejects_bad_interval():
    with pytest.raises(ValueError):
        itc.se_from_ci(1.2, 0.8)


# ---------- Negotiation ----------
def test_list_price_broad_population_fails_both_tests():
    r = ng.evaluate(0.0, "Broad (BMI ≥30 + comorbidity)", "No cap", "None")
    assert not r["icer_ok"] and not r["budget_ok"]
    assert "Cost-effectiveness" in ng.payer_reply(r) and "budget" in ng.payer_reply(r)


def test_cap_limits_spend_and_revenue():
    r = ng.evaluate(0.30, "Broad (BMI ≥30 + comorbidity)", "£150m", "None")
    assert r["spend"] == pytest.approx(150e6) and r["revenue"] == pytest.approx(150e6)
    assert r["icer"] == pytest.approx(30000) and r["accepted"]


def test_best_deal_is_acceptable_and_beats_simple_offers():
    offer, best = ng.best_deal()
    assert best["accepted"]
    simple = ng.evaluate(0.25, "Restricted (BMI ≥35 + comorbidity)", "No cap", "None")
    assert simple["accepted"] and best["revenue"] >= simple["revenue"]


def test_payer_reply_never_reveals_hidden_numbers():
    r = ng.evaluate(0.0, "Broad (BMI ≥30 + comorbidity)", "No cap", "None")
    reply = ng.payer_reply(r)
    assert "30,000" not in reply and "150" not in reply


# ---------- Critique ----------
def test_critique_scenarios_have_real_issues_and_decoys():
    for sc in cq.SCENARIOS:
        real = [i for i in sc["issues"] if i[2]]
        decoys = [i for i in sc["issues"] if not i[2]]
        assert real and decoys
        assert all(i[3] in cq.POINTS for i in real)
        assert len({i[0] for i in sc["issues"]}) == len(sc["issues"])


def test_critique_scoring():
    sc = cq.SCENARIOS[0]
    real_ids = [i[0] for i in sc["issues"] if i[2]]
    pts, max_pts, found, missed, fa = cq.score(sc, real_ids)
    assert pts == max_pts and not missed and not fa
    pts, _, _, _, fa = cq.score(sc, ["discount-rate"])
    assert pts == cq.DECOY_PENALTY and fa == ["discount-rate"]


# ---------- Page flows ----------
def _open(module):
    at = AppTest.from_file(APP, default_timeout=60).run()
    navigate(at, module)
    assert not at.exception, [e.message for e in at.exception]
    return at


@pytest.mark.parametrize("module", ["mea", "usgtn", "itc", "payergame", "critique"])
def test_pages_render(module):
    _open(module)


def test_negotiation_round_is_recorded():
    at = _open("payergame")
    next(b for b in at.button if b.label == "Make this offer").click().run()
    assert not at.exception
    assert len(at.session_state["payer_game"]["rounds"]) == 1


def test_critique_check_shows_score():
    at = _open("critique")
    next(b for b in at.button if b.label == "Check my critique").click().run()
    assert not at.exception
    assert any("Score" in m.value for m in at.markdown)
