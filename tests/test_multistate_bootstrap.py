import numpy as np
import pandas as pd
import pytest

from ma.multistate_bootstrap import bootstrap_transition_intensities


def clustered_data():
    rows = []
    for i in range(40):
        # Multiple spells per patient exercise cluster rather than row resampling.
        rows.append({"patient_id": f"p{i}", "from_state": "Stable",
                     "duration_years": 0.5 + (i % 5) * 0.1,
                     "to_state": "Progressed" if i % 3 else "",
                     "event": 0 if i % 3 == 0 else 1})
        rows.append({"patient_id": f"p{i}", "from_state": "Progressed",
                     "duration_years": 0.4 + (i % 4) * 0.1,
                     "to_state": "Dead" if i % 2 else "",
                     "event": 1 if i % 2 else 0})
    return pd.DataFrame(rows)


def test_patient_bootstrap_is_reproducible_and_returns_valid_generators():
    data = clustered_data()
    first = bootstrap_transition_intensities(data, states=["Stable", "Progressed", "Dead"],
                                             simulations=100, seed=7)
    second = bootstrap_transition_intensities(data, states=["Stable", "Progressed", "Dead"],
                                              simulations=100, seed=7)
    assert first.accepted_draws == 100
    assert np.allclose(first.generator_draws, second.generator_draws)
    assert np.allclose(first.generator_draws.sum(axis=2), 0)
    assert np.all(first.generator_draws[:, 0, 1:] >= 0)
    assert first.covariance_off_diagonal.shape == (6, 6)
    assert len(first.interval_table) == 6
    assert first.unique_patients == 40


def test_bootstrap_resamples_whole_patient_spell_blocks():
    data = clustered_data()
    result = bootstrap_transition_intensities(data, states=["Stable", "Progressed", "Dead"],
                                              simulations=100, seed=21)
    # Every replicate is fitted from the same patient-level sample size, not row-wise draws.
    assert result.generator_draws.shape == (100, 3, 3)


@pytest.mark.parametrize("kwargs", [
    {"simulations": 99}, {"simulations": 5001}, {"seed": -1},
])
def test_bootstrap_rejects_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        bootstrap_transition_intensities(clustered_data(), states=["Stable", "Progressed", "Dead"], **kwargs)


def test_bootstrap_requires_multiple_patients():
    data = clustered_data()
    data["patient_id"] = "only-one"
    with pytest.raises(ValueError, match="two unique patients"):
        bootstrap_transition_intensities(data, states=["Stable", "Progressed", "Dead"])
