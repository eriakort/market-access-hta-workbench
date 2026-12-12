import numpy as np
import pytest

from ma.survival_estimands import compare_survival_estimands


def test_exponential_rmst_has_closed_form_and_comparison():
    rate_t, rate_c, horizon = 0.1, 0.2, 10.0
    result = compare_survival_estimands(
        "exponential", {"rate": rate_t}, "exponential", {"rate": rate_c},
        observed_followup_years=3.0, horizon_years=horizon,
        landmark_times=[1.0, 3.0, 5.0, 10.0],
    )
    expected_t = (1 - np.exp(-rate_t * horizon)) / rate_t
    expected_c = (1 - np.exp(-rate_c * horizon)) / rate_c
    assert result.treatment.rmst_full_horizon == pytest.approx(expected_t, abs=1e-4)
    assert result.comparator.rmst_full_horizon == pytest.approx(expected_c, abs=1e-4)
    assert result.incremental_rmst_full_horizon == pytest.approx(expected_t - expected_c, abs=1e-4)
    assert result.treatment.median_survival == pytest.approx(np.log(2) / rate_t, abs=1e-5)


def test_median_not_reached_is_explicit():
    result = compare_survival_estimands(
        "exponential", {"rate": 0.01}, "exponential", {"rate": 0.2},
        observed_followup_years=2, horizon_years=5, landmark_times=[1, 2],
    )
    assert result.treatment.median_survival is None


@pytest.mark.parametrize("kwargs", [
    {"observed_followup_years": 6, "horizon_years": 5},
    {"observed_followup_years": 2, "horizon_years": 5, "landmark_times": [6]},
    {"observed_followup_years": 2, "horizon_years": 5, "landmark_times": [1, 1]},
    {"observed_followup_years": 2, "horizon_years": 5, "integration_step_years": 0.5},
])
def test_invalid_estimand_settings_are_rejected(kwargs):
    base = dict(treatment_family="weibull", treatment_parameters={"scale": 5, "shape": 1.2},
                comparator_family="weibull", comparator_parameters={"scale": 4, "shape": 1.1})
    base.update(kwargs)
    with pytest.raises(ValueError):
        compare_survival_estimands(**base)
