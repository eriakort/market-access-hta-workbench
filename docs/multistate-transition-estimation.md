# Estimating multi-state transition intensities from IPD

The transition-estimation engine accepts de-identified long-format at-risk spells and estimates a constant cause-specific intensity matrix for the multi-state cohort model.

## Input format

One row represents one spell in an origin state, ending at the first observed transition out of that state or at censoring:

- `patient_id`: stable pseudonymous identifier.
- `from_state`: state occupied during the spell.
- `duration_years`: positive time at risk in that origin state.
- `to_state`: destination state for an observed transition; blank for censoring.
- `event`: 1 for an observed transition, 0 for right censoring.

Do not expand a single spell into separate rows for every possible destination. A transition event has exactly one observed destination. Patients may contribute multiple sequential spells when they move through the pathway.

## Estimator

For each origin state (r), total observed person-time is (T_r). For each possible destination (s), the maximum-likelihood estimate under constant cause-specific hazards is:

[
\hat q_{rs} = d_{rs}/T_r
]

where (d_{rs}) is the observed number of transitions from (r) to (s). The diagonal is reconstructed as (q_{rr}=-\sum_{s\ne r}q_{rs}), yielding a valid generator matrix. The likelihood is the product of cause-specific event intensities and the exponential survival contribution over each spell.

The result includes transition counts, person-time, estimated intensities and transition-specific confidence intervals. Positive-event intervals use a log-rate Wald approximation; zero-event upper bounds use a Poisson bound. The selected confidence level is reported with each row. A state observed only as a destination, with no at-risk spell of its own, is treated as absorbing: its outgoing rates are fixed at zero and no intervals are estimated. Confirm that this is clinically appropriate; a state with no person-time that is not an observed destination is rejected.

## Use in the economic model

The estimated generator matrix can be reviewed and copied into the Multi-state economic model workbench. The optional patient-level bootstrap exports the point generator, empirical generator draws and off-diagonal covariance for downstream analysis. The current economic PSA does not automatically consume these bootstrap draws; an analyst must explicitly review and apply the exported draws. Check state definitions, follow-up, competing events and source-population alignment before use.

## Limitations and safeguards

- Assumes constant transition intensities within each origin state and over follow-up.
- Assumes independent, non-informative censoring conditional on supplied risk spells.
- Does not adjust for covariates, delayed entry, time-varying effects, within-patient recurrent-event dependence or state misclassification.
- The optional patient-level cluster bootstrap resamples each patient's complete spell history, preserving within-patient spell clusters.
- Bootstrap percentile intervals and the covariance matrix describe sampling uncertainty under the observed patient sampling frame. The covariance is for flattened off-diagonal intensities in row-major state order; diagonal rates are reconstructed for every draw.
- Sparse transitions can produce boundary-heavy bootstrap distributions and many zero estimates. Replicates that cannot estimate all required origin states are rejected; at least 80% of requested draws must be valid.
- Bootstrap uncertainty does not address confounding, model misspecification, informative censoring, measurement error or transportability. It is not a Bayesian posterior.
- A zero observed count is not evidence that the transition is impossible; its point estimate is zero but its upper interval remains positive.
- This is a transparent teaching and exploratory estimation method, not a validated clinical evidence synthesis or regulatory submission estimator. Validate the data structure and model independently.
