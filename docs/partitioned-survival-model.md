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
