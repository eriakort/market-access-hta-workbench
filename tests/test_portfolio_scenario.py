import pytest

from ma.portfolio_scenario import MarketScenario, evaluate_portfolio


def market(**overrides):
    values = dict(
        market="England", currency="GBP", launch_year=1, covered_lives=100000,
        eligible_rate=0.1, access_rate=0.5, uptake_year_1=0.1, uptake_year_3=0.3,
        annual_list_price=1000, rebate_rate=0.2, annual_price_growth=0.1,
        annual_persistence=0.8, admin_cost_per_eligible=5,
    )
    values.update(overrides)
    return MarketScenario(**values)


def test_market_cash_flows_separate_drug_and_admin_costs():
    result = evaluate_portfolio([market()], horizon_years=3, discount_rate=0)
    y1 = result["annual_cash_flows"][0]
    assert y1["eligible_patients"] == 10000
    assert y1["accessible_patients"] == 5000
    assert y1["treated_patients"] == 500
    assert y1["net_price"] == 800
    assert y1["drug_spend"] == 400000
    assert y1["administration_cost"] == 50000
    assert y1["payer_cost"] == 450000


def test_persistence_and_uptake_ramp_reconcile_to_target_share():
    result = evaluate_portfolio([market()], horizon_years=3)
    rows = result["annual_cash_flows"]
    assert rows[0]["treated_patients"] == 500
    assert rows[1]["retained_patients"] == 400
    assert rows[1]["treated_patients"] == 1000
    assert rows[2]["treated_patients"] == 1500


def test_launch_year_leaves_prelaunch_cash_flows_at_zero():
    rows = evaluate_portfolio([market(launch_year=3)], horizon_years=4)["annual_cash_flows"]
    assert [r["payer_cost"] for r in rows] == [0, 0, 450000, 900000]


def test_price_growth_and_rebate_apply_in_correct_order():
    rows = evaluate_portfolio([market()], horizon_years=3)["annual_cash_flows"]
    assert rows[0]["net_price"] == 800
    assert rows[2]["list_price"] == pytest.approx(1210)
    assert rows[2]["net_price"] == pytest.approx(968)


def test_discounted_npv_is_below_nominal_for_positive_costs():
    result = evaluate_portfolio([market()], horizon_years=3, discount_rate=0.05)
    summary = result["market_summaries"][0]
    assert summary["payer_cost_npv"] < summary["nominal_payer_cost"]


def test_cross_currency_outputs_are_not_combined():
    result = evaluate_portfolio([market(), market(market="Germany", currency="EUR")])
    assert result["market_count_by_currency"] == {"EUR": 1, "GBP": 1}
    assert len(result["market_summaries"]) == 2


@pytest.mark.parametrize("overrides", [
    {"eligible_rate": 1.1},
    {"rebate_rate": -0.1},
    {"annual_persistence": 1.2},
    {"annual_list_price": -1},
    {"annual_price_growth": 1.1},
    {"uptake_year_1": 0.4, "uptake_year_3": 0.2},
    {"launch_year": 6},
    {"covered_lives": -1},
])
def test_invalid_market_assumptions_are_rejected(overrides):
    with pytest.raises(ValueError):
        evaluate_portfolio([market(**overrides)], horizon_years=5)


def test_duplicate_or_empty_market_names_are_rejected():
    with pytest.raises(ValueError):
        evaluate_portfolio([market(), market(market="engLAND")])
    with pytest.raises(ValueError):
        evaluate_portfolio([market(market=" ")])


def test_empty_portfolio_and_invalid_horizon_are_rejected():
    with pytest.raises(ValueError):
        evaluate_portfolio([])
    with pytest.raises(ValueError):
        evaluate_portfolio([market()], horizon_years=0)
    with pytest.raises(ValueError):
        evaluate_portfolio([market()], discount_rate=-0.1)
