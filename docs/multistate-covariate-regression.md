# Covariate-adjusted multi-state transition models

The multi-state transition regression fits a separate cause-specific exponential proportional-intensity model for each origin/destination pair. Input is one row per at-risk spell, using the same structure as constant-intensity estimation: `patient_id`, `from_state`, `duration_years`, `to_state`, and `event` (0 censored, 1 transition). Add one or more complete numeric covariate columns and select them in the workbench.

For each transition, the likelihood uses the event indicator and spell exposure time with a log-linear intensity. A transition to another destination ends the spell and contributes exposure, but is not an event for the destination being estimated. Each transition has its own intercept and covariate coefficients. Covariates are centred at their sample means; the intercept therefore represents the intensity at mean covariate values. Hazard ratios are exp(beta), reported per one-unit increase in the original covariate.

Uncertainty uses a patient-cluster sandwich covariance estimator, aggregating spell-level scores within patient. This addresses within-patient score dependence asymptotically; it does not solve small-cluster or sparse-event problems. Zero-event transitions are kept at zero and explicitly marked as not estimable rather than assigned a fabricated coefficient. The exported generator is evaluated at mean covariates, not marginalised over the population covariate distribution.

## Assumptions and limitations

- Constant baseline intensities and time-constant multiplicative covariate effects within each transition.
- Numeric covariates only; categorical predictors must be encoded as indicator columns before upload.
- Complete covariate data; missing-value imputation is not performed.
- No delayed entry, time-varying effects, frailty, informative censoring adjustment, competing-risk regression subdistribution interpretation, or external validation.
- Wald intervals and p-values may be unreliable with sparse events or few independent patients.
- This is an educational and exploratory regression engine, not a validated submission model. Check functional form, proportionality, model fit, covariate balance and transportability independently.
