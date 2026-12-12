import numpy as np
import pytest

from ma.adjusted_competing_risks import fit_adjusted_fine_gray


def _data(n=700, seed=17):
    rng = np.random.default_rng(seed)
    treatment = rng.binomial(1, 0.5, n)
    age = rng.normal(62, 9, n)
    prior = rng.binomial(1, 0.28, n)
    # Competing exponential event times and independent administrative censoring.
    rate_event = 0.0015 * np.exp(-0.25 * treatment + 0.025 * (age - 60) + 0.35 * prior)
    rate_comp = 0.0009 * np.exp(0.035 * (age - 60) + 0.25 * prior)
    event_time = rng.exponential(1 / rate_event)
    comp_time = rng.exponential(1 / rate_comp)
    censor_time = rng.uniform(180, 1100, n)
    times = np.minimum.reduce([event_time, comp_time, censor_time])
    status = np.where((event_time <= comp_time) & (event_time <= censor_time), 1,
                      np.where((comp_time < event_time) & (comp_time <= censor_time), 2, 0))
    x = np.column_stack([treatment, (age - 60) / 10, prior])
    return times, status, x


def test_adjusted_fine_gray_returns_coefficients_and_standardized_risks():
    times, status, x = _data()
    result = fit_adjusted_fine_gray(
        times, status, x, ["Treatment", "Age per 10 years", "Prior CVD"],
        treatment_column=0, horizon=365,
    )
    assert result.n == len(times)
    assert result.events >= 20
    assert result.competing_events > 0
    assert len(result.coefficients) == 3
    assert result.treatment_sahr > 0
    assert 0 <= result.standardized_treatment_risk <= 1
    assert 0 <= result.standardized_comparator_risk <= 1
    assert result.standardized_risk_difference == pytest.approx(
        result.standardized_treatment_risk - result.standardized_comparator_risk
    )
    assert result.horizon == 365


def test_rejects_collinear_covariates():
    times, status, x = _data()
    duplicated = np.column_stack([x, x[:, 1]])
    with pytest.raises(ValueError, match="collinear"):
        fit_adjusted_fine_gray(
            times, status, duplicated,
            ["Treatment", "Age", "Prior", "Age duplicate"], horizon=365,
        )


def test_rejects_invalid_status_and_horizon():
    times, status, x = _data()
    bad = status.copy()
    bad[0] = 4
    with pytest.raises(ValueError, match="Status codes"):
        fit_adjusted_fine_gray(times, bad, x, ["Treatment", "Age", "Prior"], horizon=365)
    with pytest.raises(ValueError, match="Horizon"):
        fit_adjusted_fine_gray(times, status, x, ["Treatment", "Age", "Prior"],
                               horizon=float(np.max(times)) + 1)
