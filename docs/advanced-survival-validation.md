# Advanced survival fitting and validation

The oncology partitioned-survival page now accepts a de-identified patient-level CSV
with `follow_up_years` and `event` (1=observed event, 0=right-censored).
An optional `entry_years` column supports delayed entry/left truncation.

## Likelihood models

- Exponential: constant hazard.
- Weibull: monotonic time-varying hazard, with scale and shape parameters.
- Both fits use the right-censored likelihood; delayed-entry contributions are
  included when entry times are supplied.
- Model comparison reports log likelihood, AIC and BIC. These are relative
  in-sample fit criteria, not proof of extrapolation validity.
- An observed-information covariance in log-parameter space is calculated
  when the numerical Hessian is positive definite. Correlated parameter draws
  use a multivariate-normal approximation on that transformed scale.

## Interpretation and limitations

This is an educational maximum-likelihood implementation. It does not yet
support time-varying covariates, competing risks, recurrent events, flexible
splines, cure models, mixture models, interval censoring, robust/sandwich
variance, or external validation. Numerical observed-information uncertainty
is asymptotic and conditional on the selected family. The model comparison
does not account for model-family uncertainty in economic PSA.

Use only de-identified data, confirm time origin and event definition, inspect
data quality and censoring patterns, and validate extrapolations against
external evidence, clinical expert judgement and observed long-term outcomes.
Do not treat the best AIC model as automatically suitable for an HTA submission.
