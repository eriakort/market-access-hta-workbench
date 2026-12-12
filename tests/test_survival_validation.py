import numpy as np
import pytest

from ma.survival_validation import (
    compare_ipd_survival_models, fit_ipd_survival, sample_fitted_parameters,
)


def synthetic_ipd(seed=31, n=500):
    rng = np.random.default_rng(seed)
    event_time = rng.weibull(1.35, n) * 4.8
    censor_time = rng.exponential(7.0, n)
    observed = np.minimum(event_time, censor_time)
    event = (event_time <= censor_time).astype(int)
    return observed, event


def test_weibull_ipd_fit_uses_censoring_and_recovers_reasonable_parameters():
    times, events = synthetic_ipd()
    fit = fit_ipd_survival(times, events, "weibull")
    assert fit.n == len(times)
    assert fit.events == int(events.sum())
    assert fit.log_likelihood < 0
    assert fit.aic == pytest.approx(4 - 2 * fit.log_likelihood)
    assert fit.parameters["scale"] == pytest.approx(4.8, rel=0.2)
    assert fit.parameters["shape"] == pytest.approx(1.35, rel=0.2)
    assert fit.covariance_log_parameters is not None
    assert np.all(np.diff(fit.survival([0, 1, 2, 4])) <= 0)


def test_model_comparison_returns_aic_ranked_exponential_and_weibull():
    times, events = synthetic_ipd()
    fits = compare_ipd_survival_models(times, events)
    assert {fit.family for fit in fits} == {"exponential", "weibull"}
    assert fits[0].aic <= fits[1].aic


def test_delayed_entry_is_supported_and_changes_likelihood():
    times, events = synthetic_ipd()
    entry = np.minimum(times * 0.25, times - 1e-6)
    standard = fit_ipd_survival(times, events, "weibull")
    delayed = fit_ipd_survival(times, events, "weibull", entry_times=entry)
    assert np.isfinite(delayed.log_likelihood)
    assert delayed.log_likelihood != pytest.approx(standard.log_likelihood)


def test_correlated_parameter_draws_are_reproducible():
    times, events = synthetic_ipd()
    fit = fit_ipd_survival(times, events, "weibull")
    a = sample_fitted_parameters(fit, draws=200, seed=12)
    b = sample_fitted_parameters(fit, draws=200, seed=12)
    assert a.shape == (200, 2)
    assert np.allclose(a, b)


@pytest.mark.parametrize("times,events", [
    ([1, 2, 3], [1, 0, 1]),
    ([1, 2, np.nan, 4, 5], [1, 0, 1, 0, 1]),
    ([1, 2, 3, 4, 5], [0, 0, 0, 0, 0]),
    ([1, 2, 3, 4, 5], [1, 0, 2, 0, 1]),
])
def test_ipd_fit_rejects_invalid_data(times, events):
    with pytest.raises(ValueError):
        fit_ipd_survival(times, events)


def test_ipd_fit_rejects_invalid_delayed_entry():
    times, events = synthetic_ipd()
    with pytest.raises(ValueError, match="entry times"):
        fit_ipd_survival(times, events, entry_times=np.full(len(times), 99.0))


def test_parameter_sampling_requires_estimable_covariance():
    times, events = synthetic_ipd()
    fit = fit_ipd_survival(times, events, "exponential")
    assert fit.covariance_log_parameters is not None
    with pytest.raises(ValueError, match="draws"):
        sample_fitted_parameters(fit, draws=10)


def test_ipd_fit_exports_curve_and_observed_information_covariance():
    from ma.survival_validation import ipd_fit_to_scenario_curve

    times, events = synthetic_ipd()
    fit = fit_ipd_survival(times, events, "weibull")
    payload = ipd_fit_to_scenario_curve(fit)
    assert payload["curve"]["family"] == "weibull"
    assert set(payload["curve"]["parameters"]) == {"scale", "shape"}
    assert np.asarray(payload["parameter_covariance"]).shape == (2, 2)
    assert payload["covariance_scale"] == "log_parameters"
    assert payload["fit_statistics"]["events"] == int(events.sum())


def test_ipd_fit_export_refuses_unavailable_covariance():
    from dataclasses import replace
    from ma.survival_validation import ipd_fit_to_scenario_curve

    times, events = synthetic_ipd()
    fit = fit_ipd_survival(times, events, "exponential")
    with pytest.raises(ValueError, match="covariance is unavailable"):
        ipd_fit_to_scenario_curve(replace(fit, covariance_log_parameters=None))
