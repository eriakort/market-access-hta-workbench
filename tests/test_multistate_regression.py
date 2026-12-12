import numpy as np
import pandas as pd
import pytest

from ma.multistate_regression import fit_transition_intensity_regression


def _fixture():
    rows = []
    # Balanced synthetic spells with a strong positive x effect for A -> B.
    for patient in range(160):
        x = float(patient % 2)
        event = int(patient % 3 != 0)
        rows.append({"patient_id": f"p{patient}", "from_state": "A", "duration_years": 1.0,
                     "to_state": "B" if event else "", "event": event, "x": x})
    for patient in range(160):
        rows.append({"patient_id": f"p{patient}", "from_state": "B", "duration_years": 1.0,
                     "to_state": "", "event": 0, "x": float(patient % 2)})
    return pd.DataFrame(rows)


def test_regression_returns_valid_generator_and_covariate_effects():
    fit = fit_transition_intensity_regression(_fixture(), ["x"], states=["A", "B"])
    assert fit.generator_at_reference.shape == (2, 2)
    assert np.allclose(fit.generator_at_reference.sum(axis=1), 0)
    assert fit.generator_at_reference[0, 1] > 0
    assert {"baseline", "x"}.issubset(set(fit.coefficients.term))
    assert fit.n_patients == 160
    assert fit.reference_values["x"] == pytest.approx(0.5)


def test_zero_event_transition_is_reported_as_unestimated_not_fabricated():
    fit = fit_transition_intensity_regression(_fixture(), ["x"], states=["A", "B"])
    row = fit.coefficients.query("from_state == 'B' and to_state == 'A'").iloc[0]
    assert row.events == 0
    assert np.isnan(row.coefficient)
    assert fit.generator_at_reference[1, 0] == 0


def test_rejects_missing_or_non_numeric_covariates():
    data = _fixture()
    data.loc[0, "x"] = np.nan
    with pytest.raises(ValueError, match="complete and finite"):
        fit_transition_intensity_regression(data, ["x"], states=["A", "B"])
    data = _fixture()
    data["x"] = "unknown"
    with pytest.raises(ValueError, match="numeric"):
        fit_transition_intensity_regression(data, ["x"], states=["A", "B"])


def test_rejects_collinear_covariates():
    data = _fixture()
    data["x2"] = data["x"] * 2
    with pytest.raises(ValueError, match="collinear"):
        fit_transition_intensity_regression(data, ["x", "x2"], states=["A", "B"])
