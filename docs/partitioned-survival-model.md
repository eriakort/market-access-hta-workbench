# Oncology partitioned-survival economic model

## Model structure

The interactive model uses three mutually exclusive living/dead occupancy states derived from survival curves:

- Progression-free: PFS(t)
- Progressed disease: OS(t) − PFS(t)
- Dead: 1 − OS(t)

It enforces PFS(t) ≤ OS(t) at every model time point. Overall survival (OS), progression-free survival (PFS), and time to treatment discontinuation (ToT) are modelled separately. ToT is not assumed to equal PFS.

The engine supports exponential, Weibull, Gompertz and lognormal survival curves. Users can enter curve parameters directly or calibrate a candidate curve to digitised Kaplan–Meier coordinates. Monthly cycles are the default, with trapezoidal half-cycle occupancy and cycle-midpoint discounting. Costs are separated into drug, administration, PFS-state and progressed-state components; utilities are state-specific.

## Curve calibration limits

The built-in curve calibration minimises unweighted squared error between predicted survival probabilities and digitised KM coordinates using a deterministic coordinate search. It is not a patient-level maximum-likelihood fit. It does not use numbers at risk, censoring patterns, individual event times, or covariance of KM estimates. Its RMSE is a descriptive calibration measure only.

For a real submission, use reconstructed IPD or suitable published likelihood methods, compare statistical and visual fit, assess proportional hazards where relevant, inspect tail behaviour, and validate extrapolations against external evidence and clinical expert judgement. Do not select a curve solely by the smallest RMSE.

## Economic interpretation

- Drug acquisition cost accrues while on treatment according to the ToT curve.
- PFS and progressed-state costs accrue according to their respective occupancy.
- QALYs accrue from state occupancy multiplied by state utility.
- Costs and QALYs are discounted separately at cycle midpoints.
- Administration cost is applied once at model start.
- ICER and incremental net monetary benefit are calculated against the entered threshold.

All inputs are illustrative defaults. Currency, perspective, treatment switching, subsequent therapies, adverse events, treatment waning, cure fractions, treatment-effect extrapolation and structural alternatives must be added or justified for the target appraisal.

## Limitations and safeguards

This deterministic model does not propagate parameter, structural or model-selection uncertainty. It does not explicitly model treatment switching, subsequent treatment sequences, adverse events, or competing causes of death. Survival extrapolation beyond observed follow-up is highly uncertain. The page surfaces these limitations rather than presenting the outputs as submission-ready evidence.

The model is an educational and exploratory tool, not a validated reference-case implementation. Users must source all curve parameters, costs and utilities and document clinical and economic validation before decision use.


## Parameter uncertainty and saved scenarios

The partitioned-survival page now includes an optional parameter-only probabilistic
sensitivity analysis (PSA). It samples positive curve coefficients from
moment-matched lognormal distributions and Gompertz trend / lognormal location
coefficients from normal distributions. The entered coefficient of variation is
applied independently to each coefficient. Draws that violate PFS ≤ OS are
rejected; the accepted and rejected counts are reported.

This is a teaching distribution generator, not a fitted joint parameter
distribution. It does not estimate covariance from IPD, KM standard errors or
published model covariance matrices. Costs, utilities, curve-family choice and
model structure remain fixed. The displayed 95% ranges are simulation
percentiles under the assumed distributions, not frequentist confidence
intervals. A cost-effectiveness probability is conditional on those assumptions.

Partitioned-survival scenarios can be saved to the same account-owned modelling
workspace service as CEA, Markov, PSA and BIM. Workspaces preserve the entered
curve families and coefficients, costs, utilities, horizon, discounting and PSA
settings. Opening a workspace restores inputs and recalculates the model. Guest
workspaces remain session-only and can be exported as JSON.
