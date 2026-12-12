# Model validation, PSA uncertainty and reproducibility

## PSA page: parameter uncertainty is now real

The PSA page previously passed fixed distributions to every simulation. That produced repeated copies of the same deterministic result while presenting them as probabilistic uncertainty. It now constructs non-degenerate distributions for the uncertain inputs:

| Input | Teaching distribution | Parameterisation |
|---|---|---|
| Annual net price | Gamma | Mean and coefficient of variation |
| Persistence | Scaled beta | Mean and SD on the 0–10 year range, converted to a 10-year persistence fraction |
| Annual utility gain | Scaled beta | Mean and SD bounded to 0–0.20 |
| Events avoided | Scaled beta | Horizon total converted to annual rate and bounded to 0–0.05 |
| Event cost | Gamma | Mean and coefficient of variation |
| Standard-care annual cost | Gamma | Mean and coefficient of variation |

The base-case calculation remains deterministic. The PSA uses the separately specified uncertainty distributions and a recorded random seed. The same seed and inputs reproduce the same draw set.

### Important interpretation limits

- These default uncertainty settings are **teaching assumptions**, not evidence-derived standard errors or confidence intervals. Replace them with study-level evidence and justify each distribution before using the results in an HTA submission.
- Parameters are sampled independently. Correlations between price, persistence, utility, event rates and costs are not modelled in this teaching PSA. Where material, use joint evidence or an explicit correlation structure in a validated model.
- Persistence and event counts entered as horizon totals are converted to annualised rates for the illustrative discounted annual-flow engine. This is a simplifying approximation, not an event-timing or treatment-discontinuation model.
- The displayed 95% Monte Carlo intervals and Monte Carlo standard errors quantify simulation precision for estimated cost-effectiveness probabilities. They are **not** confidence intervals for clinical parameters and do not replace parameter uncertainty.
- EVPI remains a per-patient teaching output. Population value of information requires a relevant eligible population, decision lifetime and discounting of future information value.

## PSA engine safeguards

The model engine validates distribution names, required numeric parameters, finite values, feasible beta/scaled-beta moments, positive gamma/lognormal means, uniform bounds, optional clamps, simulation count, and output vector shape/finiteness. A PSA fails visibly rather than returning malformed or non-finite results.

## Markov model safeguards

Markov inputs now reject duplicate/empty state names, non-finite state costs/utilities, utilities above 1, non-finite cohort shares, non-integer cycle counts, non-finite cycle length or discount rate, and invalid willingness-to-pay thresholds. Negative utility values remain permitted for health states valued below death. Negative state costs are not prohibited because a model may represent net savings, but they should be explained and sourced.

These checks are input-integrity controls. They do not establish clinical validity, structural validity, calibration, external validity, or compliance with a particular HTA reference case. A reviewer must still assess model structure, parameter provenance, perspective, currency, time horizon, discounting, validation evidence and scenario suitability.
