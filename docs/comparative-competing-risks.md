# Comparative competing-risks workbench

The Analyse navigation provides a two-cohort descriptive comparison using the Aalen–Johansen estimator.

## Input
Upload a de-identified CSV with one patient per row:
- `arm`: exactly two non-empty cohort labels.
- `follow_up_years`: positive right-censored follow-up time.
- `event_type`: integer code; 0 means censored, and positive integer codes identify mutually exclusive event causes.

The page limits uploads to 2 MB and restricts evaluation horizons to the shorter maximum observed follow-up across the two cohorts.

## Outputs
For each cause and evaluation horizon:
- Treatment/index and comparator cumulative-incidence estimates.
- Absolute risk difference (treatment/index minus comparator), in percentage points.
- Risk ratio; undefined when comparator cumulative incidence is zero.
- Optional stratified patient-level bootstrap percentile intervals for the risk difference.

Bootstrap resampling is performed independently within each cohort, preserving each cohort's sample size. It is not a permutation test and does not provide a p-value.

## Interpretation
This is an unadjusted descriptive comparison, not a causal treatment-effect estimator. Differences may reflect baseline risk, case mix, treatment selection, follow-up or other confounding. Bootstrap intervals quantify sampling variability conditional on the observed cohorts; they do not address confounding, informative censoring, model uncertainty or missingness.

The estimator assumes independent right-censoring and correctly classified mutually exclusive event causes. No regression, Fine–Gray model, delayed entry, recurrent events, causal inference or extrapolation is included. Upload de-identified data only and obtain appropriate governance approval before using patient data.
