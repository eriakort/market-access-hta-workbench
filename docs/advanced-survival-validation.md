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


## Transfer IPD fits into joint PSM uncertainty

After fitting a de-identified IPD dataset, select the exponential or Weibull fit
and a target curve (intervention/comparator OS/PFS). The transfer action writes
the fitted family and parameters plus the observed-information covariance into
the first structural scenario's `parameter_covariance` map. Repeat with
appropriate datasets for other curves as needed. Review the generated scenario
JSON before running joint parameter and structural uncertainty.

The covariance is on the natural-log parameter scale and is conditional on the
fitted likelihood family. Exponential matrices use `[log(rate)]`; Weibull
matrices use `[log(scale), log(shape)]`. A fit without an estimable,
positive-definite observed-information covariance cannot be transferred into
joint PSA. The transfer does not prove that the IPD population or endpoint is
appropriate for the selected economic model curve; this requires clinical
assessment and documented evidence provenance.
