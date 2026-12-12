import numpy as np
import pytest

from ma.multistate import run_multistate_model, _uniformized_exponential


def fixture():
    return run_multistate_model(
        ["Stable", "Progressed", "Dead"],
        [[-0.18, 0.15, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]],
        [1.0, 0.0, 0.0],
        [1200, 4200, 0],
        [0.9, 0.55, 0.0],
        transition_costs=[[0, 500, 0], [0, 0, 0], [0, 0, 0]],
        horizon_years=5,
        cycle_years=1/12,
    )


def test_transition_matrix_is_stochastic_and_absorbing_state_stays_absorbing():
    result = fixture()
    assert np.allclose(result.transition_probabilities.sum(axis=1), 1)
    assert np.all(result.transition_probabilities >= 0)
    assert np.allclose(result.transition_probabilities[2], [0, 0, 1])


def test_cohort_conservation_and_monotone_dead_occupancy():
    result = fixture()
    assert np.allclose(result.occupancy.sum(axis=1), 1)
    assert np.all(np.diff(result.occupancy[:, 2]) >= -1e-12)
    assert result.occupancy[-1, 0] < result.occupancy[0, 0]


def test_rewards_and_transition_costs_are_included():
    result = fixture()
    assert result.discounted_cost > 0
    assert result.discounted_qalys > 0
    assert result.transition_cost > 0
    assert result.undiscounted_qalys >= result.discounted_qalys


def test_zero_intensity_returns_identity_transition():
    assert np.allclose(_uniformized_exponential(np.zeros((2, 2)), 1), np.eye(2))


def test_rejects_invalid_generator_and_inputs():
    with pytest.raises(ValueError, match="sum to zero"):
        run_multistate_model(["A", "B"], [[-0.2, 0.1], [0, 0]], [1, 0], [1, 0], [1, 0])
    with pytest.raises(ValueError, match="sum to 1"):
        run_multistate_model(["A", "B"], [[-0.1, 0.1], [0, 0]], [0.8, 0], [1, 0], [1, 0])
    with pytest.raises(ValueError, match="between 0 and 1"):
        run_multistate_model(["A", "B"], [[-0.1, 0.1], [0, 0]], [1, 0], [1, 0], [1.2, 0])


def test_transition_cost_matrix_must_be_nonnegative_and_zero_diagonal():
    with pytest.raises(ValueError, match="non-negative"):
        run_multistate_model(["A", "B"], [[-0.1, 0.1], [0, 0]], [1, 0], [1, 0], [1, 0],
                             transition_costs=[[0, -1], [0, 0]])


from ma.multistate import run_multistate_psa


def psa_fixture(seed=42):
    return run_multistate_psa(
        ["Stable", "Progressed", "Dead"],
        [[-0.15, 0.12, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]],
        [[-0.20, 0.17, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]],
        [1.0, 0.0, 0.0], [1200, 4200, 0], [0.9, 0.55, 0],
        treatment_intensity_cv=[[0, 0.15, 0.2], [0, 0, 0.1], [0, 0, 0]],
        comparator_intensity_cv=[[0, 0.15, 0.2], [0, 0, 0.1], [0, 0, 0]],
        horizon_years=3, simulations=100, seed=seed, willingness_to_pay=30000,
    )


def test_multistate_psa_reproducible_and_returns_nmb_probability():
    first = psa_fixture()
    second = psa_fixture()
    assert np.array_equal(first.incremental_cost, second.incremental_cost)
    assert np.array_equal(first.incremental_qalys, second.incremental_qalys)
    assert np.array_equal(first.incremental_nmb, second.incremental_nmb)
    assert 0 <= first.probability_cost_effective <= 1
    assert len(first.incremental_nmb) == 100
    assert first.nmb_interval[0] <= first.nmb_interval[1]


def test_zero_cv_psa_matches_deterministic_comparison():
    from ma.multistate import run_multistate_model
    tq = [[-0.15, 0.12, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]]
    cq = [[-0.20, 0.17, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]]
    args = (["Stable", "Progressed", "Dead"], [1, 0, 0], [1200, 4200, 0], [0.9, 0.55, 0])
    psa = run_multistate_psa(
        args[0], tq, cq, *args[1:],
        horizon_years=2, simulations=100, seed=7,
    )
    t = run_multistate_model(args[0], tq, *args[1:], horizon_years=2)
    c = run_multistate_model(args[0], cq, *args[1:], horizon_years=2)
    assert np.allclose(psa.incremental_cost, t.discounted_cost - c.discounted_cost)
    assert np.allclose(psa.incremental_qalys, t.discounted_qalys - c.discounted_qalys)


def test_psa_rejects_cv_for_structural_zero_and_invalid_simulation_count():
    base = [[-0.1, 0.1], [0, 0]]
    with pytest.raises(ValueError, match="Structural-zero"):
        run_multistate_psa(
            ["A", "B"], base, base, [1, 0], [100, 0], [0.8, 0],
            treatment_intensity_cv=[[0, 0.1], [0.1, 0]],
            horizon_years=1, simulations=100,
        )
    with pytest.raises(ValueError, match="between 100 and 10,000"):
        run_multistate_psa(
            ["A", "B"], base, base, [1, 0], [100, 0], [0.8, 0],
            horizon_years=1, simulations=20,
        )
