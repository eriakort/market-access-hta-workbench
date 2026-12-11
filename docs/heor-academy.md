# HEOR Academy: curriculum and modelling workbench

The Academy is available from the Learn navigation group.

## Pathways

- Graduate foundations: ten stages covering the decision problem, clinical evidence, diagnostic decision trees, cohort Markov models, costs/utilities/QALYs, discounting and half-cycle correction, deterministic/scenario analysis, PSA/CEAC, survival extrapolation and model defence.
- Entry-level professional: ten stages covering model protocols, advanced Markov QA, survival/partitioned survival, PSA/value of information, evidence synthesis, calibration and independent review, reproducible R/Python, budget impact, equity/DCEA and AI-assisted model validation.

Every stage has a stable identifier. HEOR is the primary domain for the technical modelling pathway; Budget Impact and Affordability is tagged primarily as Market Access with HEOR as a related domain. Specialist topics remain in the pathway without replacing core survival and validation skills.

## Diagnostic decision tree

The tree uses prevalence followed by conditional test performance:

- True positive = prevalence × sensitivity
- False negative = prevalence × (1 − sensitivity)
- False positive = (1 − prevalence) × (1 − specificity)
- True negative = (1 − prevalence) × specificity

It calculates expected test and treatment costs, true-positive treatment QALY gain and false-positive treatment QALY loss. The comparator is an explicitly specified clinical assessment strategy. This is an introductory tree, not a complete diagnostic economic evaluation: downstream adverse events, test harms, treatment duration and long-term outcomes are excluded.

## Cohort Markov model

The engine validates square transition matrices, finite probabilities, row sums, absorbing states, initial cohort conservation, reward vectors and discount rates. It rejects invalid rows rather than clipping or renormalising them. Cohort occupancy is checked for non-negativity and conservation after every cycle.

The workbench applies half-cycle correction by accruing rewards on mean start/end occupancy and discounts at the cycle midpoint. Cycle length is one year in the current exercise. Comparator and intervention are run separately and compared using incremental cost, incremental QALYs and incremental net monetary benefit:

INMB = willingness-to-pay × ΔQALY − ΔCost

The ICER is shown only when incremental QALYs are positive; dominance and negative-effect quadrants should be interpreted using incremental outcomes and NMB, not an ICER threshold shortcut.

## Introductory PSA

The PSA samples non-absorbing transition rows from Dirichlet distributions centred on the entered transition means, then recalculates both Markov strategies. CEAC points are estimated as the proportion of simulations with positive incremental NMB at each threshold. The Dirichlet concentration is explicitly a teaching prior, not an evidence-derived standard error. Utilities and costs are fixed in this first PSA exercise; a subsequent iteration should add parameter-level uncertainty for all material cost and utility inputs.

## Progress and data limitations

Academy stage-completion records are saved to the signed-in user's account in the `ma_user_progress` table under Row Level Security. They are durable across sessions but are not verified competency mastery. Assessment attempts and reviewer decisions still require further account-owned workflow integration. See [account authentication and setup](account-authentication.md).
