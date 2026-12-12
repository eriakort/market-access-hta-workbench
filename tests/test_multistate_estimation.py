import numpy as np
import pandas as pd
import pytest

from ma.multistate_estimation import estimate_transition_intensities


def sample():
    return pd.DataFrame({
        "patient_id": ["p1", "p2", "p3", "p4", "p5", "p6"],
        "from_state": ["Stable"] * 4 + ["Progressed"] * 2,
        "duration_years": [1, 2, 1, 2, 1, 3],
        "to_state": ["Progressed", "", "Dead", "", "Dead", ""],
        "event": [1, 0, 1, 0, 1, 0],
    })


def test_estimates_cause_specific_intensities_and_valid_generator():
    fit = estimate_transition_intensities(sample(), states=["Stable", "Progressed", "Dead"])
    # Stable exposure=6 years, one event to each destination.
    assert fit.generator[0, 1] == pytest.approx(1 / 6)
    assert fit.generator[0, 2] == pytest.approx(1 / 6)
    assert fit.generator[0, 0] == pytest.approx(-1 / 3)
    # Progressed exposure=4 years, one death.
    assert fit.generator[1, 2] == pytest.approx(1 / 4)
    assert np.allclose(fit.generator.sum(axis=1), 0)
    assert np.all(fit.generator - np.diag(np.diag(fit.generator)) >= 0)
    assert fit.n_events == 3 and fit.n_spells == 6


def test_zero_event_transition_has_zero_rate_and_finite_upper_bound():
    fit = estimate_transition_intensities(sample(), states=["Stable", "Progressed", "Dead"])
    row = fit.table.query("from_state == 'Progressed' and to_state == 'Stable'").iloc[0]
    assert row.intensity_per_year == 0
    assert row.ci_lower == 0
    assert np.isfinite(row.ci_upper) and row.ci_upper > 0


@pytest.mark.parametrize("column,value", [
    ("duration_years", 0), ("event", 2), ("event", np.nan),
])
def test_rejects_invalid_spell_data(column, value):
    data = sample()
    data.loc[0, column] = value
    with pytest.raises(ValueError):
        estimate_transition_intensities(data)


def test_rejects_inconsistent_event_destination_and_state_set():
    data = sample()
    data.loc[0, "to_state"] = ""
    with pytest.raises(ValueError, match="must specify"):
        estimate_transition_intensities(data)
    with pytest.raises(ValueError, match="included"):
        estimate_transition_intensities(sample(), states=["Stable", "Progressed"])


def test_rejects_missing_origin_person_time():
    data = sample()
    with pytest.raises(ValueError, match="no observed person-time"):
        estimate_transition_intensities(data, states=["Stable", "Progressed", "Dead", "Unknown"])
