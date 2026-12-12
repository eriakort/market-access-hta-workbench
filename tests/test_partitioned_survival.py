import numpy as np
import pytest

from ma.partitioned_survival import (
    CURVE_FAMILIES, ArmInputs, SurvivalCurve, fit_parametric_curve,
    run_partitioned_survival,
)


def curve(family="exponential", **parameters):
    if family == "exponential":
        return SurvivalCurve(family, {"rate": parameters.get("rate", 0.1)})
    return SurvivalCurve(family, parameters)


def arm(name, os_rate, pfs_rate, drug_cost=1000):
    return ArmInputs(
        name=name,
        os=curve(rate=os_rate),
        pfs=curve(rate=pfs_rate),
        treatment_duration=curve(rate=0.4),
        drug_cost_per_month=drug_cost,
        administration_cost=500,
        pfs_cost_per_month=250,
        progressed_cost_per_month=1200,
        pfs_utility=0.8,
        progressed_utility=0.55,
    )


@pytest.mark.parametrize("family,params", [
    ("exponential", {"rate": 0.2}),
    ("weibull", {"scale": 5.0, "shape": 1.3}),
    ("gompertz", {"rate": 0.1, "trend": 0.04}),
    ("lognormal", {"mu": 1.5, "sigma": 0.7}),
])
def test_parametric_survival_curves_are_bounded_and_monotone(family, params):
    times = np.linspace(0, 20, 101)
    values = SurvivalCurve(family, params).survival(times)
    assert values[0] == pytest.approx(1.0)
    assert np.all((values >= 0) & (values <= 1))
    assert np.all(np.diff(values) <= 1e-10)


def test_all_supported_curve_families_fit_monotone_km_coordinates():
    times = [1, 2, 3, 4, 5, 6]
    values = [0.94, 0.86, 0.77, 0.67, 0.58, 0.49]
    for family in CURVE_FAMILIES:
        fit = fit_parametric_curve(times, values, family)
        predicted = fit.curve.survival(times)
        assert np.isfinite(fit.rmse)
        assert fit.n_points == len(times)
        assert np.all(np.diff(predicted) <= 1e-10)
        assert "not an IPD" in fit.calibration_warning


def test_km_fit_rejects_bad_or_non_monotone_coordinates():
    with pytest.raises(ValueError, match="at least three"):
        fit_parametric_curve([1, 2], [0.9, 0.8], "weibull")
    with pytest.raises(ValueError, match="non-increasing"):
        fit_parametric_curve([1, 2, 3], [0.9, 0.95, 0.7], "weibull")
    with pytest.raises(ValueError, match="unique"):
        fit_parametric_curve([1, 1, 3], [0.9, 0.8, 0.7], "weibull")


def test_partitioned_survival_model_conserves_state_occupancy_and_calculates_economics():
    result = run_partitioned_survival(arm("Treatment", 0.07, 0.16),
                                      arm("Control", 0.09, 0.22, drug_cost=0))
    assert result.cycles == 240
    assert result.treatment.life_years > result.comparator.life_years
    assert result.treatment.pfs_years + result.treatment.progressed_years == pytest.approx(
        result.treatment.life_years, abs=1e-8
    )
    assert result.treatment.qalys > result.comparator.qalys
    assert np.isfinite(result.incremental_cost)
    assert np.isfinite(result.incremental_nmb)


def test_partitioned_survival_rejects_pfs_above_os():
    bad = ArmInputs(
        "Bad", curve(rate=0.2), curve(rate=0.1), curve(rate=0.5),
        100, 0, 0, 0, 0.8, 0.5,
    )
    with pytest.raises(ValueError, match="PFS survival cannot exceed OS"):
        run_partitioned_survival(bad, arm("Control", 0.1, 0.2))


@pytest.mark.parametrize("kwargs", [
    {"horizon_years": 0}, {"horizon_years": 2.5}, {"cycles_per_year": 0},
    {"discount_cost": float("nan")}, {"threshold": -1},
])
def test_partitioned_survival_rejects_invalid_model_settings(kwargs):
    with pytest.raises(ValueError):
        run_partitioned_survival(arm("Treatment", 0.08, 0.18),
                                 arm("Control", 0.1, 0.2), **kwargs)


def test_partitioned_survival_rejects_invalid_costs_and_utilities():
    invalid = ArmInputs(
        "Invalid", curve(rate=0.1), curve(rate=0.2), curve(rate=0.4),
        -1, 0, 0, 0, 0.8, 0.5,
    )
    with pytest.raises(ValueError, match="costs cannot be negative"):
        run_partitioned_survival(invalid, arm("Control", 0.1, 0.2))



def test_partitioned_survival_psa_is_reproducible_and_reports_uncertainty():
    from ma.partitioned_survival import run_partitioned_survival_psa

    kwargs = dict(
        horizon_years=5, cycles_per_year=4, parameter_cv=0.10,
        simulations=100, seed=77, threshold=30000,
    )
    first = run_partitioned_survival_psa(
        arm("Treatment", 0.07, 0.16), arm("Control", 0.09, 0.22, drug_cost=0), **kwargs
    )
    second = run_partitioned_survival_psa(
        arm("Treatment", 0.07, 0.16), arm("Control", 0.09, 0.22, drug_cost=0), **kwargs
    )
    assert first.accepted_draws == 100
    assert first.rejected_draws >= 0
    assert first.probability_cost_effective() == pytest.approx(second.probability_cost_effective())
    assert np.allclose(first.incremental_cost, second.incremental_cost)
    assert np.allclose(first.incremental_qaly, second.incremental_qaly)
    assert set(first.summary()) == {
        "incremental_cost_95", "incremental_qaly_95", "incremental_nmb_95"
    }


@pytest.mark.parametrize("kwargs", [
    {"parameter_cv": -0.1}, {"parameter_cv": 0.8},
    {"simulations": 99}, {"simulations": 5001}, {"seed": -1},
])
def test_partitioned_survival_psa_rejects_invalid_settings(kwargs):
    from ma.partitioned_survival import run_partitioned_survival_psa

    with pytest.raises(ValueError):
        run_partitioned_survival_psa(
            arm("Treatment", 0.07, 0.16), arm("Control", 0.09, 0.22),
            horizon_years=2, **kwargs,
        )


def test_subsequent_therapy_switching_adds_post_progression_cost_and_reports_exposure():
    from dataclasses import replace
    treatment = replace(
        arm("Treatment", 0.08, 0.16, drug_cost=1000),
        subsequent_therapy_switch_probability=0.5,
        subsequent_therapy_cost_per_month=2000,
    )
    comparator = arm("Control", 0.09, 0.18, drug_cost=1000)
    base = run_partitioned_survival(arm("Treatment", 0.08, 0.16, 1000), comparator,
                                    horizon_years=5)
    pathway = run_partitioned_survival(treatment, comparator, horizon_years=5)
    assert pathway.treatment.subsequent_therapy_years > 0
    assert pathway.treatment.total_cost > base.treatment.total_cost


def test_adverse_events_add_expected_cost_and_reduce_qalys():
    from dataclasses import replace
    base_arm = arm("Treatment", 0.08, 0.16, drug_cost=1000)
    ae_arm = replace(base_arm, adverse_event_rate_per_treatment_year=2.0,
                     adverse_event_cost=500, adverse_event_disutility=0.02)
    comparator = arm("Control", 0.09, 0.18, drug_cost=1000)
    base = run_partitioned_survival(base_arm, comparator, horizon_years=5)
    with_ae = run_partitioned_survival(ae_arm, comparator, horizon_years=5)
    assert with_ae.treatment.expected_adverse_events == pytest.approx(
        with_ae.treatment.time_on_treatment_years * 2.0
    )
    assert with_ae.treatment.total_cost > base.treatment.total_cost
    assert with_ae.treatment.qalys < base.treatment.qalys


@pytest.mark.parametrize("changes", [
    {"subsequent_therapy_switch_probability": 1.1},
    {"subsequent_therapy_cost_per_month": -1},
    {"adverse_event_rate_per_treatment_year": float("nan")},
    {"adverse_event_cost": -1},
    {"adverse_event_disutility": -0.1},
])
def test_invalid_post_progression_and_adverse_event_inputs_are_rejected(changes):
    from dataclasses import replace
    treatment = replace(arm("Treatment", 0.08, 0.16), **changes)
    with pytest.raises(ValueError):
        run_partitioned_survival(treatment, arm("Control", 0.09, 0.18), horizon_years=3)



def test_mixture_cure_weibull_has_long_term_survival_plateau():
    curve = SurvivalCurve("mixture_cure_weibull", {
        "scale": 4.0, "shape": 1.3, "cure_fraction": 0.25,
    })
    times = np.linspace(0, 1000, 1001)
    values = curve.survival(times)
    assert values[0] == pytest.approx(1.0)
    assert values[-1] == pytest.approx(0.25, abs=1e-8)
    assert np.all(np.diff(values) <= 1e-10)
    assert np.all((values >= 0.25) & (values <= 1.0))


@pytest.mark.parametrize("parameters", [
    {"scale": 0, "shape": 1.2, "cure_fraction": 0.2},
    {"scale": 5, "shape": 0, "cure_fraction": 0.2},
    {"scale": 5, "shape": 1.2, "cure_fraction": 1.0},
    {"scale": 5, "shape": 1.2, "cure_fraction": -0.1},
])
def test_mixture_cure_weibull_rejects_invalid_parameters(parameters):
    with pytest.raises(ValueError, match="mixture-cure Weibull"):
        SurvivalCurve("mixture_cure_weibull", parameters).survival([0, 1, 5])


def test_mixture_cure_curve_integrates_in_partitioned_survival_model():
    treatment = ArmInputs(
        "Treatment",
        SurvivalCurve("mixture_cure_weibull", {
            "scale": 8, "shape": 1.2, "cure_fraction": 0.25,
        }),
        SurvivalCurve("weibull", {"scale": 3.5, "shape": 1.1}),
        curve(rate=0.3), 1000, 100, 200, 900, 0.8, 0.5,
    )
    comparator = arm("Comparator", 0.12, 0.2)
    result = run_partitioned_survival(treatment, comparator, horizon_years=20)
    assert result.treatment.life_years > 0
    assert np.isfinite(result.incremental_qaly)


def test_mixture_cure_fraction_psa_is_reproducible_and_bounded():
    from ma.partitioned_survival import _sample_curve
    rng1 = np.random.default_rng(42)
    rng2 = np.random.default_rng(42)
    original = SurvivalCurve("mixture_cure_weibull", {
        "scale": 5, "shape": 1.2, "cure_fraction": 0.3,
    })
    first = _sample_curve(original, 0.1, rng1)
    second = _sample_curve(original, 0.1, rng2)
    assert first.parameters == second.parameters
    assert 0 <= first.parameters["cure_fraction"] < 1
