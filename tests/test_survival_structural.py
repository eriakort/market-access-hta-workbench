import pytest

from ma.partitioned_survival import ArmInputs, SurvivalCurve
from ma.survival_structural import run_structural_uncertainty


def make_arm(name, os_rate, pfs_rate, drug=500):
    return ArmInputs(
        name, SurvivalCurve("exponential", {"rate": os_rate}),
        SurvivalCurve("exponential", {"rate": pfs_rate}),
        SurvivalCurve("exponential", {"rate": 0.4}),
        drug, 100, 200, 800, 0.8, 0.5,
    )


def scenario(label, weight, tx_os=0.08, tx_pfs=0.16, ctrl_os=0.10, ctrl_pfs=0.20):
    def curve(rate):
        return {"family": "exponential", "parameters": {"rate": rate}}
    return {
        "label": label, "weight": weight,
        "treatment_os": curve(tx_os), "treatment_pfs": curve(tx_pfs),
        "comparator_os": curve(ctrl_os), "comparator_pfs": curve(ctrl_pfs),
    }


def test_structural_scenarios_normalise_weights_and_report_weighted_outputs():
    result = run_structural_uncertainty(
        make_arm("Treatment", 0.08, 0.16), make_arm("Comparator", 0.10, 0.20),
        [scenario("Base family", 1), scenario("Alternative family", 3, 0.09, 0.18)],
        horizon_years=5, cycles_per_year=4,
    )
    assert sum(result.normalized_weights) == pytest.approx(1.0)
    assert result.normalized_weights == pytest.approx((0.25, 0.75))
    assert result.expected_incremental_nmb == pytest.approx(
        0.25 * result.scenarios[0].incremental_nmb
        + 0.75 * result.scenarios[1].incremental_nmb
    )
    assert 0 <= result.probability_cost_effective <= 1
    assert result.incremental_nmb_interval[0] <= result.incremental_nmb_interval[1]


def test_structural_analysis_keeps_economic_inputs_fixed_and_scenario_curves_change_results():
    tx, ctrl = make_arm("Treatment", 0.08, 0.16), make_arm("Comparator", 0.10, 0.20)
    result = run_structural_uncertainty(
        tx, ctrl,
        [scenario("Favourable", 1, 0.06, 0.12), scenario("Less favourable", 1, 0.12, 0.24)],
        horizon_years=5,
    )
    assert result.scenarios[0].incremental_qaly != pytest.approx(
        result.scenarios[1].incremental_qaly
    )


@pytest.mark.parametrize("scenarios", [
    [], [scenario("zero", 0)], [scenario("negative", -1)],
    [{"label": "incomplete", "weight": 1}],
])
def test_structural_analysis_rejects_invalid_scenario_sets(scenarios):
    with pytest.raises(ValueError):
        run_structural_uncertainty(
            make_arm("Treatment", 0.08, 0.16), make_arm("Comparator", 0.10, 0.20),
            scenarios, horizon_years=3,
        )


def test_structural_analysis_rejects_pfs_above_os_in_any_candidate():
    with pytest.raises(ValueError, match="PFS survival cannot exceed OS"):
        run_structural_uncertainty(
            make_arm("Treatment", 0.08, 0.16), make_arm("Comparator", 0.10, 0.20),
            [scenario("Invalid", 1, tx_os=0.2, tx_pfs=0.1)],
            horizon_years=3,
        )
