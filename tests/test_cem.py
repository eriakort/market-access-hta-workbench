import math
import sys
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT  # noqa: E402

from ma import cem  # noqa: E402

APP = str(REPO_ROOT / "app.py")
D = cem.DEFAULTS


def test_cohort_is_conserved_and_non_negative():
    for treated in (False, True):
        for pf, pr, dd in cem._arm(D, treated)["trace"]:
            assert pf + pr + dd == pytest.approx(1.0)
            assert min(pf, pr, dd) >= -1e-12


def test_first_cycle_by_hand():
    p = dict(D, horizon=1, dr_cost=0.0, dr_qaly=0.0)
    comp = cem._arm(p, False)
    pf1 = 1 - D["p_die_pf"] - D["p_prog"]
    pr1 = D["p_prog"]
    avg_pf, avg_pr = (1 + pf1) / 2, pr1 / 2
    assert comp["qaly"] == pytest.approx(avg_pf * D["u_pf"] + avg_pr * D["u_prog"])
    assert comp["cost"] == pytest.approx(avg_pf * (D["c_pf"] + D["c_comp"]) + avg_pr * D["c_prog"])
    # treatment arm: probability -> rate -> HR -> probability
    trt = cem._arm(p, True)
    p_t = 1 - math.exp(math.log(1 - D["p_prog"]) * D["hr"])
    assert trt["trace"][1][1] == pytest.approx(p_t)


def test_no_effect_and_same_price_means_no_difference():
    r = cem.run(dict(D, hr=1.0, c_drug=D["c_comp"]))
    assert r["inc_qaly"] == pytest.approx(0, abs=1e-12)
    assert r["inc_cost"] == pytest.approx(0, abs=1e-9)
    assert math.isinf(r["icer"])


def test_directions():
    base = cem.run(D)
    assert base["inc_qaly"] > 0
    assert cem.run(dict(D, hr=0.4))["inc_qaly"] > base["inc_qaly"]
    assert cem.run(dict(D, dr_qaly=0.0))["inc_qaly"] > base["inc_qaly"]
    assert cem.run(dict(D, waning="Stops at once", wane_start=3))["inc_qaly"] < base["inc_qaly"]
    assert cem.run(dict(D, waning="Fades linearly", wane_start=3, wane_end=8))["inc_qaly"] < base["inc_qaly"]
    assert cem.run(dict(D, max_tx_years=2))["inc_cost"] < base["inc_cost"]


def test_effect_remaining_shapes():
    assert list(cem.effect_remaining(dict(D, horizon=4))) == [1, 1, 1, 1]
    assert list(cem.effect_remaining(dict(D, horizon=4, waning="Stops at once", wane_start=2))) == [1, 1, 0, 0]
    fades = cem.effect_remaining(dict(D, horizon=6, waning="Fades linearly", wane_start=2, wane_end=4))
    assert list(fades) == [1, 1, 1, 0.5, 0, 0]


def test_threshold_price_hits_threshold():
    price = cem.threshold_price(D, 30000)
    assert 0 < price < D["c_drug"]
    assert cem.run(dict(D, c_drug=price))["icer"] == pytest.approx(30000, rel=1e-9)
    assert cem.threshold_price(dict(D, hr=1.0), 30000) is None


def test_defaults_sit_near_threshold_for_teaching():
    icer = cem.run(D)["icer"]
    assert 30000 < icer < 40000


def test_tornado_sorted_and_flags_decision_changes():
    df = cem.tornado(D, 30000)
    assert list(df["Swing"]) == sorted(df["Swing"], reverse=True)
    assert set(df["key"]) == set(cem.dsa_ranges(D))
    for _, row in df.iterrows():
        assert row["Changes decision"] == ((row["NMB at low"] >= 0) != (row["NMB at high"] >= 0))


def test_distribution_parameters():
    a, b = cem.beta_params(0.2, 0.02)
    assert a / (a + b) == pytest.approx(0.2)
    assert math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1))) == pytest.approx(0.02)
    k, s = cem.gamma_params(1000, 200)
    assert k * s == pytest.approx(1000)
    assert math.sqrt(k) * s == pytest.approx(200)
    with pytest.raises(ValueError):
        cem.beta_params(0.5, 0.6)


def test_psa_reproducible_and_centred():
    a = cem.psa(D, n=3000, seed=7)
    b = cem.psa(D, n=3000, seed=7)
    assert a.equals(b)
    det = cem.run(D)
    assert a["inc_qaly"].mean() == pytest.approx(det["inc_qaly"], rel=0.05)
    assert a["inc_cost"].mean() == pytest.approx(det["inc_cost"], rel=0.05)
    drawn = cem.draw(D, 20000, seed=3)
    assert np.median(drawn["hr"]) == pytest.approx(D["hr"], rel=0.02)
    assert drawn["c_drug"] == D["c_drug"]  # price is fixed


def test_ceac_and_evpi():
    sims = cem.psa(D, n=2000, seed=1)
    cv = cem.ceac(sims, [0, 30000, 100000, 1e6])
    probs = list(cv["P(cost-effective)"])
    assert probs[0] == 0.0 and probs[-1] > 0.95
    assert all(0 <= p <= 1 for p in probs)
    assert cem.evpi(sims, 30000) >= 0
    # at a zero threshold the cheaper comparator always wins, so there is no decision uncertainty
    assert (sims["inc_cost"] > 0).all()
    assert cem.evpi(sims, 0) == pytest.approx(0.0, abs=1e-6)


def test_localisation_data_and_scoring():
    for case in cem.COUNTRY_CASES.values():
        assert case["url"].startswith("https://")
        assert 0 <= case["dr_cost"] <= 0.06 and 0 <= case["dr_qaly"] <= 0.06
    assert cem.COUNTRY_CASES["Netherlands (Zorginstituut)"]["dr_cost"] == 0.03
    perfect = {item: must for item, must, _ in cem.LOCALISE_ITEMS}
    assert cem.score_localisation(perfect)[0] == len(cem.LOCALISE_ITEMS)
    correct, total, wrong = cem.score_localisation({})
    assert correct == sum(1 for _, must, _ in cem.LOCALISE_ITEMS if not must) and len(wrong) == total - correct


def test_objection_scenarios_change_the_icer():
    base = cem.run(D)["icer"]
    for o in cem.OBJECTIONS:
        if o["scenario"]:
            assert set(o["scenario"]) <= set(D)
            assert cem.run(dict(D, **o["scenario"]))["icer"] != pytest.approx(base)


def test_page_apply_country_rates():
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["nav"] = "cem"
    at.run()
    assert not at.exception
    at.selectbox(key="cem_country").select("Netherlands (Zorginstituut)").run()
    at.button(key="cem_apply_rates").click().run()
    assert not at.exception
    assert at.number_input(key="cem_drc").value == pytest.approx(3.0)
    assert at.number_input(key="cem_drq").value == pytest.approx(1.5)
