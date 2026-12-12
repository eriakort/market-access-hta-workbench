# Competing-risks workbench

The Analyse navigation includes an interactive Aalen–Johansen workbench for de-identified patient-level CSV data.

## Input
- `follow_up_years`: positive observed follow-up time.
- `event_type`: integer event code; `0` means right-censored, and each positive integer denotes one mutually exclusive event cause.
- At least two paired records and at least one observed event are required.
- Maximum upload size: 2 MB.

## Outputs
- Event-free survival and cause-specific cumulative-incidence functions (CIFs).
- User-defined labels for numeric event causes.
- Estimates at user-selected times within observed follow-up.
- Optional patient-level bootstrap percentile intervals (100–2,000 draws in the UI; fixed seed).
- Observed event counts by cause.

The page uses the reusable estimator in `ma/competing_risks.py`. Competing events are retained in the risk process when estimating absolute event probabilities; they are not treated as ordinary censoring. The page does not persist uploaded patient-level data or results to Supabase.

## Interpretation and limitations
This is a non-parametric descriptive estimator. It assumes independent right-censoring and correctly classified mutually exclusive causes. Bootstrap intervals quantify patient-sampling variability conditional on the observed cohort and estimator. They do not address confounding, model uncertainty, informative censoring, missing causes or measurement error.

No delayed entry/left truncation, recurrent events, regression, Fine–Gray subdistribution hazards, IPCW, causal inference or extrapolation is implemented. Upload de-identified data only and obtain appropriate governance approval before using patient data.
