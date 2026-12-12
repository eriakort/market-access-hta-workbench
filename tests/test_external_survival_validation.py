import numpy as np
import pytest

from ma.external_survival_validation import validate_external_survival


def synthetic_external(seed=18, n=400):
    rng = np.random.default_rng(seed)
    event_time = rng.weibull(1.25, n) * 5.0
    censor_time = rng.exponential(9.0, n)
    observed = np.minimum(event_time, censor_time)
    event = (event_time <= censor_time).astype(int)
    return observed, event


def test_external_validation_reports_km_calibration_and_ipcw_brier():
    times, events = synthetic_external()
    result = validate_external_survival(
        times, events, family="weibull",
        parameters={"scale": 5.0, "shape": 1.25},
        evaluation_times=[1.0, 2.0, 3.0, 4.0],
    )
    assert result.n == len(times)
    assert result.events == int(events.sum())
    assert len(result.calibration) == 4
    assert len(result.brier_scores) >= 2
    assert np.isfinite(result.integrated_brier_score)
    assert all(0 <= row["external_km_survival"] <= 1 for row in result.calibration)


def test_external_validation_is_not_a_model_fitting_operation():
    times, events = synthetic_external()
    result = validate_external_survival(
        times, events, family="exponential", parameters={"rate": 0.2},
        evaluation_times=[1.0, 2.0],
    )
    assert result.calibration[0]["predicted_survival"] == pytest.approx(np.exp(-0.2))


@pytest.mark.parametrize("kwargs", [
    {"evaluation_times": [1.0]},
    {"evaluation_times": [2.0, 1.0]},
    {"evaluation_times": [1.0, 99.0]},
    {"family": "gompertz"},
])
def test_external_validation_rejects_invalid_settings(kwargs):
    times, events = synthetic_external()
    base = dict(family="weibull", parameters={"scale": 5.0, "shape": 1.2},
                evaluation_times=[1.0, 2.0])
    base.update(kwargs)
    with pytest.raises(ValueError):
        validate_external_survival(times, events, **base)


def test_external_validation_requires_independent_cohort_size_and_events():
    with pytest.raises(ValueError, match="at least 10"):
        validate_external_survival([1, 2, 3], [1, 0, 1], family="exponential",
                                   parameters={"rate": 0.2}, evaluation_times=[1, 2])
