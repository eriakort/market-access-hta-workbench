import pytest

from ma.coverage_design import UTMDesign, evaluate_utm_design


def base(**changes):
    values = dict(
        eligible_patients=1000, pa_approval_rate=.7, appeal_rate=.4,
        appeal_success_rate=.5, step_completion_rate=.8, reauthorisation_rate=.75,
        persistence_rate=.6, pa_minutes=12, appeal_minutes=20, reauth_minutes=8,
        cost_per_review=18, pa_bmi_min=30, label_bmi_min=27, label_bmi_max=40,
        comorbidity_required=False, label_requires_comorbidity=False,
        step_required=True, step_label_compatible=True, quantity_limit_days=28,
        labelled_supply_days=28, reauthorisation_months=12,
    )
    values.update(changes)
    return UTMDesign(**values)


def test_flow_includes_successful_appeals_before_step_and_persistence():
    result = evaluate_utm_design(base())
    assert result["patients"]["initially_approved"] == pytest.approx(700)
    assert result["patients"]["appeals"] == pytest.approx(120)
    assert result["patients"]["appeal_approved"] == pytest.approx(60)
    assert result["patients"]["approved_after_appeal"] == pytest.approx(760)
    assert result["patients"]["step_completed"] == pytest.approx(608)
    assert result["patients"]["reauthorised"] == pytest.approx(456)
    assert result["patients"]["persistent"] == pytest.approx(273.6)


def test_admin_burden_is_transparent():
    result = evaluate_utm_design(base())
    expected_minutes = 1000 * 12 + 120 * 20 + 608 * 8
    assert result["admin_hours"] == pytest.approx(expected_minutes / 60)
    assert result["admin_cost"] == pytest.approx((1000 + 120 + 608) * 18)


@pytest.mark.parametrize("changes,code", [
    ({"pa_bmi_min": 42}, "label_population_mismatch"),
    ({"comorbidity_required": True}, "additional_comorbidity_gate"),
    ({"step_label_compatible": False}, "step_label_conflict"),
    ({"quantity_limit_days": 14}, "quantity_limit_conflict"),
])
def test_policy_conflicts_are_flagged(changes, code):
    result = evaluate_utm_design(base(**changes))
    assert code in {f["code"] for f in result["findings"]}
    assert result["decision"] == "Review required"


def test_no_reauthorisation_skips_that_hurdle_and_admin_cost():
    result = evaluate_utm_design(base(reauthorisation_months=0))
    assert result["patients"]["reauthorised"] == pytest.approx(result["patients"]["step_completed"])
    assert result["admin_hours"] == pytest.approx((1000 * 12 + 120 * 20) / 60)


@pytest.mark.parametrize("changes", [
    {"eligible_patients": -1}, {"eligible_patients": 1.5},
    {"pa_approval_rate": 1.2}, {"appeal_success_rate": -0.1},
    {"label_bmi_min": 41, "label_bmi_max": 40},
    {"quantity_limit_days": 0}, {"reauthorisation_months": 5},
])
def test_invalid_design_inputs_are_rejected(changes):
    with pytest.raises(ValueError):
        evaluate_utm_design(base(**changes))


def test_empty_cohort_has_zero_access_without_division_error():
    result = evaluate_utm_design(base(eligible_patients=0))
    assert result["access_rate"] == 0
    assert result["patients"]["persistent"] == 0
