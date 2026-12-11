import pytest

from ma.launch_readiness import LaunchInputs, evaluate_market, rank_launch_sequence


def inputs(**overrides):
    values = dict(
        market="England (NICE)", eligible_patients=10000, covered_lives=1000000,
        uptake=(0.08, 0.15, 0.25), list_price=10000, discount=0.2,
        access_rate=0.7, persistence=0.8, annual_capacity=10000,
        erp_erosion=0.05, budget_headroom=10_000_000,
        regulatory=1.0, hta_evidence=0.9, payer_coverage=0.8,
        supply=0.9, field_execution=0.8, medical_support=0.8,
        data_infrastructure=0.7,
    )
    values.update(overrides)
    return LaunchInputs(**values)


def test_launch_math_reconciles_access_price_and_budget():
    result = evaluate_market(inputs())
    y1 = result["years"][0]
    assert result["weighted_access"] == pytest.approx(0.56)
    assert result["net_price"] == pytest.approx(7600)
    assert y1["demand_patients"] == pytest.approx(448)
    assert y1["treated_patients"] == pytest.approx(448)
    assert y1["budget_impact"] == pytest.approx(448 * 7600)
    assert y1["pmpm"] == pytest.approx(448 * 7600 / 1_000_000 / 12)


def test_regulatory_and_supply_are_hard_stops():
    assert evaluate_market(inputs(regulatory=0.8))["decision"] == "Hold"
    assert evaluate_market(inputs(annual_capacity=100))["decision"] == "Hold"


def test_budget_and_readiness_gaps_make_conditional_go():
    result = evaluate_market(inputs(budget_headroom=1000, hta_evidence=0.5))
    assert result["decision"] == "Conditional go"
    assert any("budget headroom" in flag for flag in result["flags"])
    assert any("HTA evidence" in flag for flag in result["flags"])


@pytest.mark.parametrize("field,value", [
    ("discount", 1.1), ("access_rate", -0.1), ("persistence", 1.2),
    ("regulatory", True), ("erp_erosion", 1.1),
])
def test_rates_reject_invalid_values(field, value):
    with pytest.raises(ValueError):
        evaluate_market(inputs(**{field: value}))


def test_uptake_must_be_three_non_decreasing_years():
    with pytest.raises(ValueError, match="non-decreasing"):
        evaluate_market(inputs(uptake=(0.2, 0.1, 0.3)))
    with pytest.raises(ValueError, match="Exactly three"):
        evaluate_market(inputs(uptake=(0.1, 0.2)))


def test_zero_covered_lives_does_not_divide_by_zero():
    result = evaluate_market(inputs(covered_lives=0))
    assert result["years"][0]["pmpm"] is None


def test_ranker_penalises_unresolved_risks_and_is_deterministic():
    ready = evaluate_market(inputs(market="Ready"))
    risk = evaluate_market(inputs(market="Risk", hta_evidence=0.4, payer_coverage=0.3))
    ranked = rank_launch_sequence([risk, ready])
    assert ranked[0]["market"] == "Ready"
    assert ranked[1]["risk_flags"] > ranked[0]["risk_flags"]
