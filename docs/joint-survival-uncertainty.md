# Joint survival parameter and structural uncertainty

The oncology PSM supports a nested simulation that combines:

- Outer, explicitly declared structural scenario weights across alternative OS/PFS curve families and parameters.
- Within-scenario correlated log-parameter draws for exponential and Weibull curves, using a supplied covariance matrix on the log-parameter scale.
- Recalculation of incremental cost, QALYs and NMB for every accepted draw.
- A weighted cost-effectiveness probability and weighted 2.5th/97.5th percentile interval for incremental NMB.

## Covariance input

Each scenario may add a `parameter_covariance` object keyed by any of:
`treatment_os`, `treatment_pfs`, `comparator_os`, `comparator_pfs`.
Matrices must be symmetric positive definite and ordered as follows:

- Exponential: `[rate]`.
- Weibull: `[scale, shape]`.

The matrix is covariance on the natural-log parameter scale. The corresponding curve's entered parameter values are the multivariate-normal mean on that scale. Curves without a matrix are held fixed. This allows observed-information covariance from a censored-IPD fit to be entered, but does not automatically transfer a fit to an arm or establish that a dataset is appropriate for that curve.

## Interpretation and limitations

Outer scenario weights are user-specified judgements, not posterior probabilities or weights inferred from AIC/BIC. Within-curve covariance is represented, but covariance between different curves, arms, survival and non-survival inputs is not. Costs, utilities, ToT, subsequent therapy and adverse-event inputs remain fixed. The model rejects draws that violate PFS ≤ OS and reports rejected counts; it fails rather than silently accepting a materially incomplete simulation.

The weighted NMB percentiles describe the specified nested simulation assumptions, not frequentist confidence intervals or automatically calibrated Bayesian credible intervals. Results depend on candidate structures, weights, parameter means and covariance quality. Validate all inputs and extrapolations against clinical evidence, external data and expert judgement before HTA use.
