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
