import pytest

from ma.mea_portfolio import simulate_chronic_contracts


def base(**changes):
    values = dict(
        patients=1000, annual_price=3000, years=3, annual_persistence=.8,
        annual_price_growth=.02, discount_rate=.03, confidential_discount=.25,
        volume_cap=700, above_cap_rebate=.5, response_rate=.6,
        assessment_months=6, nonresponse_refund=1, admin_cost_per_patient=40,
    )
    values.update(changes)
    return simulate_chronic_contracts(**values)


def test_cohort_persistence_and_price_growth_are_applied_by_year():
    result = base()
    assert [r["persistent_patients"] for r in result["annual"]] == pytest.approx([1000, 800, 640])
    assert [r["annual_list_price"] for r in result["annual"]] == pytest.approx([3000, 3060, 3121.2])


def test_outcomes_contract_separates_payer_admin_from_company_revenue():
    result = base()
    outcome = next(x for x in result["contracts"] if x["contract"] == "Outcomes-based agreement")
    assert outcome["payer_admin_total"] == pytest.approx((1000 + 800 + 640) * 40)
    assert outcome["payer_nominal_total"] > outcome["company_nominal_revenue"]
    assert outcome["company_revenue_npv"] < outcome["payer_npv"]


def test_full_refund_for_nonresponders_reduces_outcomes_drug_spend():
    full_refund = base(nonresponse_refund=1)
    no_refund = base(nonresponse_refund=0)
    full = next(x for x in full_refund["contracts"] if x["contract"] == "Outcomes-based agreement")
    none = next(x for x in no_refund["contracts"] if x["contract"] == "Outcomes-based agreement")
    assert full["company_nominal_revenue"] < none["company_nominal_revenue"]


def test_price_volume_cap_rebates_only_volume_above_cap():
    result = base(years=1, annual_persistence=1, annual_price_growth=0)
    cap = next(x for x in result["contracts"] if x["contract"] == "Price-volume cap")
    assert cap["company_nominal_revenue"] == pytest.approx(700 * 3000 + 300 * 3000 * .5)


def test_zero_persistence_after_year_one_produces_zero_later_cohort():
    result = base(annual_persistence=0)
    assert result["annual"][1]["persistent_patients"] == 0
    assert result["annual"][2]["persistent_patients"] == 0


@pytest.mark.parametrize("changes", [
    {"patients": -1}, {"patients": 1.5}, {"years": 0}, {"years": 21},
    {"annual_price": -1}, {"annual_persistence": 1.1},
    {"discount_rate": -0.1}, {"confidential_discount": 1.1},
    {"volume_cap": -1}, {"above_cap_rebate": -0.1},
    {"response_rate": 1.1}, {"assessment_months": 0},
    {"nonresponse_refund": 1.1}, {"admin_cost_per_patient": -1},
])
def test_invalid_contract_inputs_are_rejected(changes):
    with pytest.raises(ValueError):
        base(**changes)


def test_empty_cohort_has_zero_costs_without_division_error():
    result = base(patients=0)
    assert all(row["payer_nominal_total"] == 0 for row in result["contracts"])
    assert all(row["effective_payer_cost_per_persistent_patient"] == 0 for row in result["contracts"])
