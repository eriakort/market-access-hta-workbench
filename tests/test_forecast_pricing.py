import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import REPO_ROOT  # noqa: E402

from ma import forecast as fc  # noqa: E402
from ma import pricing_rules as pr  # noqa: E402

BASE = dict(population=50e6, prevalence=0.2, diagnosed=0.3, treated=0.1, eligible=0.6, peak_share=0.25,
            persistence=0.6, net_price=2000.0)


# ---------- Forecast ----------
def test_uptake_curve_reaches_and_holds_peak():
    assert fc.uptake_fraction(5, 5, 1.3) == 1.0
    assert fc.uptake_fraction(8, 5, 1.3) == 1.0
    assert 0 < fc.uptake_fraction(1, 5, 2.0) < fc.uptake_fraction(1, 5, 0.8) < 1
    assert fc.uptake_fraction(1, 0, 1.0) == 1.0


def test_quick_peak_by_hand():
    # 50m × 20% × 30% × 10% × 60% × 25% = 45,000 patients; × 60% × 2,000 = 54m
    assert fc.quick_peak(**BASE) == pytest.approx(54e6)


def test_forecast_peak_equals_quick_peak_without_price_change():
    df = fc.forecast(**{k: v for k, v in BASE.items()}, years_to_peak=5, uptake_exponent=1.3, price_change=0.0,
                     horizon=8, loe_year=None)
    assert df["Revenue"].max() == pytest.approx(fc.quick_peak(**BASE))
    assert df.loc[df["Year"] == 5, "Patients treated"].item() == pytest.approx(45_000)


def test_loss_of_exclusivity_erodes_share():
    df = fc.forecast(**BASE, years_to_peak=3, uptake_exponent=1.0, price_change=0.0, horizon=8,
                     loe_year=5, loe_erosion=0.6)
    rev = df.set_index("Year")["Revenue"]
    assert rev[6] == pytest.approx(rev[5] * 0.4)
    assert rev[7] == pytest.approx(rev[5] * 0.16)


def test_tornado_ranks_drivers_and_caps_rates():
    tor = fc.tornado(BASE)
    assert list(tor["Range"]) == sorted(tor["Range"], reverse=True)
    # price and population scale linearly: ±20% of 54m
    price = tor.set_index("Driver").loc["net_price"]
    assert price["High"] == pytest.approx(54e6 * 0.2) and price["Low"] == pytest.approx(-54e6 * 0.2)


# ---------- US IRA ----------
@pytest.mark.parametrize("years,pct", [(9, 0.75), (11.9, 0.75), (12, 0.65), (16, 0.65), (16.1, 0.40), (25, 0.40)])
def test_ira_ceiling_schedule(years, pct):
    assert pr.ira_ceiling_pct(years) == pct


def test_ira_timeline_small_molecule_vs_biologic():
    assert pr.ira_timeline(2019, "Small molecule") == (2026, 2028)
    assert pr.ira_timeline(2019, "Biologic") == (2030, 2032)


def test_ira_ceiling_is_lower_of_net_and_statutory():
    assert pr.ira_mfp_ceiling(1000, 700, 10) == (700, 0.75)
    assert pr.ira_mfp_ceiling(1000, 900, 13) == (650, 0.65)


# ---------- Germany AMNOG ----------
def test_amnog_guardrails():
    assert pr.amnog_price_rule("No added benefit", 60000, True)[0] == pytest.approx(54000)
    assert pr.amnog_price_rule("No added benefit", 60000, False)[0] == 60000
    assert pr.amnog_price_rule("Less benefit", 60000, True)[0] == pytest.approx(54000)
    assert pr.amnog_price_rule("Minor", 60000, True)[0] == 60000
    assert pr.amnog_price_rule("Non-quantifiable", 60000, False)[0] is None
    assert pr.amnog_price_rule("Considerable", 60000, True)[0] is None
    assert pr.amnog_price_rule("Major", 60000, True)[0] is None
    with pytest.raises(ValueError):
        pr.amnog_price_rule("Huge", 1, True)


def test_mfg_confidential_discount():
    assert pr.mfg_confidential(10000) == pytest.approx(9100)


# ---------- France ----------
def test_french_guarantee():
    eu4 = {"Germany": 3000, "Italy": 2700, "Spain": 2500, "UK": 2878}
    assert pr.fr_price_guarantee("II", eu4) == 2500
    assert pr.fr_price_guarantee("III", eu4, made_in_france=True) == 3000
    assert pr.fr_price_guarantee("IV", eu4) is None
    assert pr.fr_price_guarantee("V", eu4) is None
    with pytest.raises(ValueError):
        pr.fr_price_guarantee("VI", eu4)


# ---------- UK ----------
def test_uk_net_revenue_vpag():
    net, sales, pay = pr.uk_net_revenue(1000, 0.25, 0.155)
    assert sales == 750 and pay == pytest.approx(116.25) and net == pytest.approx(633.75)


# ---------- Pages ----------
@pytest.mark.parametrize("module", ["forecast", "pricing"])
def test_pages_render_with_defaults(module):
    at = AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=60).run()
    at.sidebar.radio[0].set_value(module).run()
    assert not at.exception, [e.message for e in at.exception]


def test_pricing_lab_amnog_default_warns_when_above_guardrail():
    at = AppTest.from_file(str(REPO_ROOT / "app.py"), default_timeout=60).run()
    at.sidebar.radio[0].set_value("pricing").run()
    at.number_input(key="de_neg").set_value(70000.0).run()
    assert any("above what the guardrail allows" in w.value for w in at.warning)
