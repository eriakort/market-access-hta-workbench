# External survival validation

The **External survival validation** page evaluates a locked exponential or
Weibull survival model against an independent right-censored IPD cohort. It
does not refit the model on the validation cohort.

## Data contract

Upload a de-identified CSV with:
- `follow_up_years`: positive observed follow-up time in years.
- `event`: 1 for the event of interest and 0 for right censoring.

At least 10 records, two observed events and one censored record are required.
Evaluation horizons must be prespecified, strictly increasing and no later than
the maximum observed validation follow-up.

## Outputs

- External Kaplan–Meier survival at each evaluation horizon, with Greenwood
  standard error, number at risk, model-predicted survival and calibration error.
- IPCW Brier scores using a reverse-Kaplan–Meier estimate of the censoring
  distribution. Horizons with inadequate censoring support are omitted.
- Integrated Brier score across supported evaluation horizons.

## Interpretation and limitations

This implementation assumes independent censoring and requires adequate
censoring support. IPCW estimates can be unstable when the probability of
remaining uncensored is small; the support floor is explicit in the engine.
The integrated score is a trapezoidal average over the reported horizons, not
a full continuous-time integrated Brier score. Calibration and prediction error
do not establish population transportability, causal validity, or long-term
extrapolation plausibility. The user must establish that the validation cohort,
endpoint, time origin, treatment context and estimand are clinically relevant.
Use only de-identified data and prespecify evaluation horizons before reviewing
validation results.
