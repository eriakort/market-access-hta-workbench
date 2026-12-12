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

## Limitations

This is a cohort model with constant transition intensities. It does not fit intensities from IPD, represent patient heterogeneity, estimate history-dependent transition effects unless users add tunnel states, or propagate parameter uncertainty. Transition costs are expected cohort flows, not a microsimulation of individual events. The output is a transparent teaching and scenario-analysis engine, not a validated submission model. Validate structure, parameter sources and implementation independently before decision use.
