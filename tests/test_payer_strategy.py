import pytest

from ma.payer_strategy import PayerSegment, evaluate_payer_portfolio


def segment(name="Commercial", **changes):
    values = dict(
        name=name, lives_share=0.6, eligible_rate=0.1, access_rate=0.5,
        gross_annual_price=12000, rebate_rate=0.25, admin_cost_per_eligible=100,
    )
    values.update(changes)
    return PayerSegment(**values)


def test_portfolio_reconciles_patient_flow_spend_and_pmpm():
    result = evaluate_payer_portfolio(100000, [segment()])
    row = result["segments"][0]
    totals = result["totals"]
    assert row["covered_lives"] == pytest.approx(60000)
    assert row["eligible_patients"] == pytest.approx(6000)
    assert row["treated_patients"] == pytest.approx(3000)
    assert row["net_price"] == pytest.approx(9000)
    assert row["drug_spend"] == pytest.approx(27000000)
    assert row["administrative_cost"] == pytest.approx(600000)
    assert totals["payer_cost"] == pytest.approx(27600000)
    assert totals["pmpm"] == pytest.approx(23)
    assert totals["weighted_access_rate"] == pytest.approx(.5)


def test_uncovered_segment_can_be_represented_with_zero_access():
    result = evaluate_payer_portfolio(100000, [
        segment("Commercial"),
        segment("Medicaid", lives_share=.4, access_rate=0, rebate_rate=0),
    ])
    medicaid = result["segments"][1]
    assert medicaid["eligible_patients"] == pytest.approx(4000)
    assert medicaid["treated_patients"] == 0
    assert medicaid["drug_spend"] == 0


@pytest.mark.parametrize("changes", [
    {"lives_share": -0.1}, {"eligible_rate": 1.1}, {"access_rate": -0.1},
    {"rebate_rate": 1.1}, {"gross_annual_price": -1},
    {"admin_cost_per_eligible": float("inf")},
])
def test_invalid_segment_inputs_are_rejected(changes):
    with pytest.raises(ValueError):
        evaluate_payer_portfolio(1000, [segment(**changes)])


def test_segment_shares_cannot_exceed_one():
    with pytest.raises(ValueError, match="sum to 1"):
        evaluate_payer_portfolio(1000, [
            segment("A", lives_share=.7), segment("B", lives_share=.4),
        ])


def test_names_must_be_unique_and_nonempty():
    with pytest.raises(ValueError, match="unique"):
        evaluate_payer_portfolio(1000, [segment("A"), segment("A")])
    with pytest.raises(ValueError, match="unique"):
        evaluate_payer_portfolio(1000, [segment("  ")])


@pytest.mark.parametrize("lives", [-1, 1.5, True])
def test_covered_lives_must_be_a_nonnegative_integer(lives):
    with pytest.raises(ValueError):
        evaluate_payer_portfolio(lives, [segment()])
