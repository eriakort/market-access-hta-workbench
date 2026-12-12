# Restricted mean survival and extrapolation diagnostics

The Survival estimands page compares two locked parametric survival curves using:
- Median survival, reported as not reached if the curve remains above 0.5 at the horizon.
- Landmark survival probabilities at user-specified times.
- Restricted mean survival time (RMST), the area under the survival curve up to a
  prespecified truncation horizon.
- Incremental RMST for the intervention versus comparator.
- A decomposition of RMST into the portion within the stated observed follow-up
  window and the additional modelled area beyond that window.

The observed-window quantity is still integrated from the entered parametric
curve; it is not an empirical Kaplan–Meier estimate. RMST depends on the
truncation horizon. The extrapolated portion depends on the selected curve
family and parameters. Compare plausible families and use external validation
where available. This tool does not infer a treatment effect, account for
censoring, or quantify parameter/structural uncertainty. It is an estimand
exploration and teaching aid, not a replacement for a prespecified statistical
analysis plan.


The estimands explorer supports the mixture-cure Weibull family as an
explicit long-term event-free mixture assumption. The plateau is user-entered,
not inferred from Kaplan–Meier coordinates; interpret it cautiously and
stress-test against non-cure parametric families.
