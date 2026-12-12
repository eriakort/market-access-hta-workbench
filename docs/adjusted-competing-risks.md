# Covariate-adjusted competing-risks regression

Upload de-identified patient-level CSV data with:
- `follow_up_years`: positive observed follow-up time (the UI label is generic; the numeric unit must be consistent).
- `event_type`: 0 = right-censored, 1 = event of interest, 2 = mutually exclusive competing event.
- A binary treatment column coded exactly 0/1.
- One or more numeric, pre-specified baseline covariates. Encode categorical variables as numeric indicators before upload.

The workbench fits a Fine–Gray subdistribution-hazard regression with a weighted Breslow partial likelihood. Competing-event patients remain in later subdistribution risk sets using estimated inverse censoring weights. The page reports coefficient-level subdistribution hazard ratios and model-based Wald intervals, plus g-computed standardized absolute risks under treatment=1 and treatment=0 averaged over the observed covariate distribution.

## Interpretation and limitations

The subdistribution hazard ratio is not a risk ratio or a cause-specific hazard ratio. Always interpret it alongside absolute cumulative-incidence estimates. Standardized risks are model-based counterfactual predictions; they do not establish causal effects. Causal interpretation requires exchangeability, positivity, correct specification and appropriate handling of informative censoring.

This educational implementation uses a simplified weighted Breslow likelihood and Kaplan–Meier censoring weights. It does not propagate censoring-model uncertainty, implement delayed entry, time-varying covariates, robust/clustered variance, multiple imputation, competing-risk prediction calibration, or bootstrap inference. Small-sample inference and tie handling are simplified. Inspect event support, collinearity and overlap; the model refuses rank-deficient covariate matrices. Independent statistical validation is required before adapting it for real-world decision use. Upload de-identified data only and obtain appropriate governance approval.
