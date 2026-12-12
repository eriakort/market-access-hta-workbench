import numpy as np
import pytest

from ma.multistate import run_multistate_empirical_psa


def empirical_draws():
    treatment = []
    comparator = []
    for rate in [0.08, 0.10, 0.12, 0.14, 0.16]:
        treatment.append([[-rate - 0.03, rate, 0.03], [0.0, -0.22, 0.22], [0, 0, 0]])
        comparator.append([[-rate - 0.03, rate, 0.03], [0.0, -0.22, 0.22], [0, 0, 0]])
    return np.asarray(treatment), np.asarray(comparator)


def test_empirical_psa_is_reproducible_and_reports_economic_outcomes():
    treatment, comparator = empirical_draws()
    kwargs = dict(
        states=["Stable", "Progressed", "Dead"],
        treatment_generator_draws=treatment,
        comparator_generator_draws=comparator[::-1],
        initial_distribution=[1, 0, 0],
        state_costs=[1200, 4200, 0],
        state_utilities=[0.9, 0.55, 0],
        horizon_years=3,
        simulations=100,
        seed=17,
        willingness_to_pay=30000,
    )
    first = run_multistate_empirical_psa(**kwargs)
    second = run_multistate_empirical_psa(**kwargs)
    assert np.array_equal(first.incremental_cost, second.incremental_cost)
    assert np.array_equal(first.incremental_qalys, second.incremental_qalys)
    assert np.array_equal(first.incremental_nmb, second.incremental_nmb)
    assert 0 <= first.probability_cost_effective <= 1
    assert first.treatment_source_draws == 5
    assert first.comparator_source_draws == 5
    assert first.nmb_interval[0] <= first.nmb_interval[1]


def test_empirical_psa_keeps_empirical_joint_transition_draws():
    treatment, comparator = empirical_draws()
    result = run_multistate_empirical_psa(
        ["Stable", "Progressed", "Dead"], treatment, comparator,
        [1, 0, 0], [1000, 4000, 0], [0.9, 0.5, 0],
        horizon_years=1, simulations=100, seed=2,
    )
    assert result.simulations == 100
    assert len(np.unique(result.incremental_cost)) > 1


def test_empirical_psa_rejects_invalid_generator_draws_and_settings():
    treatment, comparator = empirical_draws()
    invalid = treatment.copy()
    invalid[0, 0, 0] = 0.0
    with pytest.raises(ValueError, match="sum to zero"):
        run_multistate_empirical_psa(
            ["Stable", "Progressed", "Dead"], invalid, comparator,
            [1, 0, 0], [1000, 4000, 0], [0.9, 0.5, 0], simulations=100,
        )
    with pytest.raises(ValueError, match="between 100 and 10,000"):
        run_multistate_empirical_psa(
            ["Stable", "Progressed", "Dead"], treatment, comparator,
            [1, 0, 0], [1000, 4000, 0], [0.9, 0.5, 0],
            simulations=20,
        )
