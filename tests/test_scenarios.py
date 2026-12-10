import pytest

from ma import cem, scenarios


def test_default_inputs_pass_validation():
    assert scenarios.validate_parameters(cem.DEFAULTS) == []


def test_invalid_probabilities_and_utilities_are_flagged():
    params = dict(cem.DEFAULTS, p_prog=0.9, p_die_pf=0.2, u_pf=1.2)
    findings = scenarios.validate_parameters(params)
    assert any("exceed 1" in item for item in findings)
    assert any("u_pf" in item for item in findings)


def test_hazard_ratio_interval_must_contain_estimate():
    params = dict(cem.DEFAULTS, hr=0.9, hr_lo=0.5, hr_hi=0.8)
    assert any("confidence interval" in item for item in scenarios.validate_parameters(params))


def test_waning_and_treatment_duration_are_consistent_with_horizon():
    params = dict(cem.DEFAULTS, horizon=5, waning="Fades linearly",
                  wane_start=4, wane_end=8, max_tx_years=7)
    findings = scenarios.validate_parameters(params)
    assert any("waning" in item.lower() for item in findings)
    assert any("treatment duration" in item.lower() for item in findings)


def test_scenario_reconciles_arm_totals_and_nmb():
    result = scenarios.run_scenario("Base case", cem.DEFAULTS, 30000)
    assert result["inc_cost_reconciles"]
    assert result["inc_qaly_reconciles"]
    assert result["nmb_reconciles"]
    assert result["inc_cost"] == pytest.approx(result["trt_cost"] - result["comp_cost"])
    assert result["inc_qaly"] == pytest.approx(result["trt_qaly"] - result["comp_qaly"])


def test_scenario_comparison_preserves_distinct_assumptions():
    base = {"name": "Base", "params": dict(cem.DEFAULTS), "threshold": 30000}
    lower_price = dict(cem.DEFAULTS, c_drug=1000)
    optimistic = {"name": "Lower price", "params": lower_price, "threshold": 30000}
    results = scenarios.compare_scenarios([base, optimistic])
    assert [r["name"] for r in results] == ["Base", "Lower price"]
    assert results[1]["inc_cost"] < results[0]["inc_cost"]
    assert results[1]["nmb"] > results[0]["nmb"]


def test_scenario_names_are_unique_case_insensitively():
    entry = {"name": "Base", "params": dict(cem.DEFAULTS), "threshold": 30000}
    duplicate = {"name": "base", "params": dict(cem.DEFAULTS), "threshold": 30000}
    with pytest.raises(ValueError, match="unique"):
        scenarios.compare_scenarios([entry, duplicate])


def test_invalid_scenario_is_rejected_before_model_execution():
    params = dict(cem.DEFAULTS, c_drug=-10)
    with pytest.raises(ValueError, match="c_drug"):
        scenarios.run_scenario("Invalid", params, 30000)


def test_empty_scenario_comparison_returns_empty_list():
    assert scenarios.compare_scenarios([]) == []
