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


## Post-progression treatment and adverse events

Each model arm can now specify:
- The proportion of progressed-disease occupancy receiving subsequent therapy.
- Monthly cost while receiving that subsequent therapy.
- Expected adverse-event rate per treatment-year.
- Cost per adverse event.
- QALY loss per adverse event.

Subsequent-therapy exposure is calculated as the entered switching proportion
multiplied by progressed-disease occupancy over time. This is an expected
resource-use approximation; it does not change OS/PFS, apply a treatment
effect after switching, or estimate causal adjustment for treatment crossover.
Use an explicit treatment-sequence or switching-adjusted survival model when
the clinical question requires those effects.

Adverse-event burden is calculated as treatment exposure multiplied by the
entered event rate. Costs and QALY loss are applied per expected event and
discounted over time. This simplified implementation assumes a constant rate
while on treatment and does not distinguish event grades, recurrent-event
dependence, timing within cycle, or competing risks. Use event-specific
incidence, duration, severity, management costs and disutilities for a
decision-grade model.

The current survival PSA continues to vary survival-curve coefficients only;
these additional pathway and adverse-event inputs remain fixed. Do not treat
these simplified expected-value inputs as evidence-derived unless supported
by cited clinical and economic sources.


## Model-family and structural uncertainty

The PSM page accepts an explicit JSON list of alternative OS/PFS curve structures
for intervention and comparator. Each scenario has a label, non-negative weight,
and four curve definitions (family plus parameter map). The engine re-runs the
economic model for every candidate while holding time-on-treatment curves,
costs, utilities, subsequent-therapy and adverse-event assumptions fixed.
Scenario weights are normalised and used to calculate weighted incremental cost,
QALYs, NMB and the probability of positive NMB. The page also reports a
weighted scenario interval for incremental NMB.

Weights are transparent user-specified judgements. They are not estimated from
RMSE, AIC/BIC, nor presented as posterior model probabilities. The scenario
interval is a weighted range across the supplied candidate structures, not a
confidence or credible interval. This implementation addresses curve-family
structural sensitivity only; it does not represent every possible structural
choice (for example cure fractions, treatment waning, treatment switching
effects, competing risks, or alternative state structures). It also does not
combine parameter-level PSA draws with model-family uncertainty in a nested
simulation. Candidate curves must be clinically plausible, supported by observed
data and checked against external evidence and expert judgement.


## Mixture-cure survival model

The PSM and survival-estimands pages also support a **mixture-cure Weibull**
curve. Its survival function is

`S(t) = c + (1 - c) \u00d7 exp(-(t / scale)^shape)`

where `c` is the long-term event-free mixture fraction and the Weibull term
describes time to event among the susceptible fraction. The curve approaches
`c` rather than zero. This can represent a scenario with a long-term survivor
fraction; it does not establish that patients are clinically cured.

The cure fraction is an explicit user assumption, not automatically estimated
from digitised Kaplan–Meier coordinates. Parameter-only PSM PSA samples the
fraction from a moment-matched beta distribution and samples the positive
Weibull parameters using the existing lognormal approach. The model still
assumes a homogeneous mixture and does not model cure-fraction covariates,
competing risks, or uncertainty about the existence of a cured subgroup.
Do not interpret the mixture fraction as a biological cure rate without
supporting evidence.
