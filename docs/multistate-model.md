# Multi-state economic model

The multi-state engine models a cohort moving among mutually exclusive health states using a continuous-time transition-intensity (generator) matrix. It converts the generator to a cycle-specific transition matrix with **uniformization** (matrix-exponential calculation without a SciPy dependency), then accumulates state occupancy, costs, QALYs and one-off transition costs.

## Inputs

- Unique state names.
- Generator matrix (Q), with non-negative off-diagonal intensities, diagonal equal to negative total exit intensity, and each row summing to zero. Intensities are per year.
- Initial state distribution summing to one.
- Annual non-negative state costs and state utilities from 0 to 1.
- Optional non-negative transition-cost matrix with a zero diagonal.
- Horizon, cycle length (at most one year), and separate cost and utility discount rates.

## Outputs and conventions

The engine reports the transition matrix, state occupancy at every cycle, accumulated state-years, discounted and undiscounted costs/QALYs, and transition costs. State rewards use average start/end occupancy (half-cycle convention); transition costs use expected off-diagonal end-of-cycle flows. Discounting uses cycle-midpoint timing.

## Comparative transition-intensity PSA

The comparative PSA samples treatment and comparator off-diagonal transition intensities independently from moment-matched lognormal distributions. Users specify a coefficient-of-variation (CV) matrix for each strategy. A zero CV fixes an intensity at its mean; a zero mean is a structural-zero transition and must have zero CV. Each sampled generator's diagonal is recalculated as the negative sum of its sampled outgoing intensities, preserving a valid generator.

The PSA returns simulation draws for incremental costs, QALYs and net monetary benefit (NMB), percentile simulation intervals, and the proportion of draws with positive incremental NMB at the selected willingness-to-pay threshold. It supports 100–10,000 draws and a reproducible random seed.

## Limitations

This is a cohort model with constant transition intensities. It does not fit intensities from IPD, represent patient heterogeneity, estimate history-dependent transition effects unless users add tunnel states, or propagate uncertainty in state costs, utilities, transition costs, initial shares, or discount rates. Transition intensities are sampled independently within each arm; cross-transition and cross-arm correlation are not represented. PSA intervals are simulation intervals conditional on the specified distributions and model structures, not confidence or credible intervals. Structural uncertainty is not addressed by this PSA. Transition costs are expected cohort flows, not a microsimulation of individual events. The output is a transparent teaching and scenario-analysis engine, not a validated submission model. Validate structure, parameter sources and implementation independently before decision use.


## Empirical patient-bootstrap economic PSA

The multi-state workbench can propagate patient-cluster bootstrap generator draws into a comparative economic PSA. Estimate transitions separately for the treatment and comparator populations, run the patient-level bootstrap for each, and export each arm's generator-draw JSON. Upload both files and ensure their state names and order match the active model.

For each economic simulation, one empirical generator matrix is sampled with replacement from each arm's bootstrap distribution. Because each matrix is sampled as a complete object, the empirical within-arm dependence among transition intensities is retained. The model then recalculates discounted costs and QALYs and derives incremental costs, QALYs, NMB and the probability of positive incremental NMB at the selected willingness-to-pay threshold.

This approach replaces the independent lognormal CV approximation for transition intensities with an empirical sampling distribution. It does not pair treatment and comparator patients, estimate cross-arm covariance, or propagate uncertainty in state costs, utilities, transition costs, initial shares or discount rates. Bootstrap sampling uncertainty remains conditional on each source population and the constant-intensity cohort model. The resulting percentile ranges are simulation intervals, not confidence or credible intervals for the economic decision parameter.


## Covariate-adjusted transition regression

The companion regression workbench fits separate cause-specific exponential proportional-intensity models for each origin/destination transition. It uses numeric covariates, patient-cluster sandwich standard errors and reports a generator at mean covariate values. Zero-event transitions are explicitly left unestimated. See [the detailed methods note](multistate-covariate-regression.md) for assumptions and limitations.
