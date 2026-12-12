# Competing-risks cumulative-incidence workbench

The reusable Aalen-Johansen engine estimates non-parametric cause-specific
cumulative-incidence functions (CIFs) from right-censored individual patient
data. Event code 0 denotes censoring; each positive integer denotes a mutually
exclusive event cause. Outputs include event-free survival, each cause's CIF,
risk-set sizes and cause-specific event counts.

## Method

When one event prevents another from occurring, treating the competing event
as ordinary censoring and using one minus Kaplan-Meier overestimates the
absolute probability of the event of interest. At each distinct event time,
the Aalen-Johansen estimator updates each CIF using pre-event event-free
survival multiplied by that cause's event count divided by the full risk set.
Tied causes share the same pre-event survival and risk set. Event-free survival
plus all CIFs is checked to sum to one.

## Uncertainty and limitations

Optional patient-level non-parametric bootstrap intervals are reported at a
fixed, sorted time grid. Seed and accepted draw count are returned. Intervals
describe sampling variability conditional on observed cohort and event coding;
they do not address confounding, informative censoring, misclassified causes,
transportability or treatment-effect estimation. The implementation assumes
independent right-censoring and mutually exclusive causes. It does not support
delayed entry, recurrent events, time-varying covariates, clustered data,
IPCW, cause-specific regression, Fine-Gray regression or extrapolation. It is
not a causal estimator. Use de-identified data and obtain expert review of
time zero, censoring and event definitions before interpretation.
