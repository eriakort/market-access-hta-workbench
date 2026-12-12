import numpy as np
import pytest

from ma.partitioned_survival import ArmInputs, SurvivalCurve
from ma.survival_structural_joint import run_joint_survival_uncertainty


def arm(name, os_rate, pfs_rate):
    return ArmInputs(
        name, SurvivalCurve("exponential", {"rate": os_rate}),
        SurvivalCurve("exponential", {"rate": pfs_rate}),
        SurvivalCurve("exponential", {"rate": 0.4}),
        500, 100, 200, 800, 0.8, 0.5,
    )


def scenario(label="Base", weight=1.0, tx_os=0.08, tx_pfs=0.16):
    def curve(rate):
        return {"family": "exponential", "parameters": {"rate": rate}}
    return {
        "label": label, "weight": weight,
        "treatment_os": curve(tx_os), "treatment_pfs": curve(tx_pfs),
        "comparator_os": curve(0.10), "comparator_pfs": curve(0.20),
    }


def test_joint_analysis_is_reproducible_and_combines_outer_weights():
    base = scenario()
    alternative = scenario("Alternative", 3, 0.09, 0.18)
    first = run_joint_survival_uncertainty(
        arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
        [base, alternative], draws_per_scenario=100, seed=77,
        horizon_years=3, cycles_per_year=4,
    )
    second = run_joint_survival_uncertainty(
        arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
        [base, alternative], draws_per_scenario=100, seed=77,
        horizon_years=3, cycles_per_year=4,
    )
    assert first.expected_incremental_nmb == pytest.approx(second.expected_incremental_nmb)
    assert first.normalized_weights == pytest.approx((0.25, 0.75))
    assert first.total_accepted_draws == 200
    assert 0 <= first.probability_cost_effective <= 1
    assert first.incremental_nmb_interval[0] <= first.incremental_nmb_interval[1]


def test_joint_analysis_uses_log_parameter_covariance():
    item = scenario()
    item["parameter_covariance"] = {
        "treatment_os": [[0.04]],
        "treatment_pfs": [[0.04]],
    }
    result = run_joint_survival_uncertainty(
        arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
        [item], draws_per_scenario=100, seed=8,
        horizon_years=3, cycles_per_year=4,
    )
    assert result.scenarios[0].accepted_draws == 100
    assert np.isfinite(result.expected_incremental_cost)


@pytest.mark.parametrize("draws", [0, 99, 5001, True])
def test_joint_analysis_rejects_invalid_draw_counts(draws):
    with pytest.raises(ValueError, match="draws_per_scenario"):
        run_joint_survival_uncertainty(
            arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
            [scenario()], draws_per_scenario=draws,
        )


def test_joint_analysis_rejects_non_positive_definite_covariance():
    item = scenario()
    item["parameter_covariance"] = {"treatment_os": [[0.0]]}
    with pytest.raises(ValueError, match="positive definite"):
        run_joint_survival_uncertainty(
            arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
            [item], draws_per_scenario=100,
        )


def test_joint_analysis_rejects_pfs_os_incoherent_mean_curves():
    with pytest.raises(ValueError, match="valid draws"):
        run_joint_survival_uncertainty(
            arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
            [scenario(tx_os=0.20, tx_pfs=0.10)], draws_per_scenario=100,
            horizon_years=3, cycles_per_year=4,
        )


def test_ipd_fit_covariance_payload_runs_through_joint_psa():
    from ma.survival_validation import fit_ipd_survival, ipd_fit_to_scenario_curve

    rng = np.random.default_rng(99)
    event_time = rng.exponential(8.0, 400)
    censor_time = rng.exponential(12.0, 400)
    observed = np.minimum(event_time, censor_time)
    events = (event_time <= censor_time).astype(int)
    fit = fit_ipd_survival(observed, events, "exponential")
    transferred = ipd_fit_to_scenario_curve(fit)
    item = scenario()
    item["treatment_os"] = transferred["curve"]
    item["parameter_covariance"] = {
        "treatment_os": transferred["parameter_covariance"]
    }
    result = run_joint_survival_uncertainty(
        arm("Treatment", 0.08, 0.16), arm("Comparator", 0.10, 0.20),
        [item], draws_per_scenario=100, seed=19,
        horizon_years=3, cycles_per_year=4,
    )
    assert result.total_accepted_draws == 100
    assert np.isfinite(result.expected_incremental_nmb)
