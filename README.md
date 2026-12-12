# HEMA Workbench

A practical learning, modelling and decision-support platform for Health Economics, Market Access and HTA professionals.

**Focus drug:** Tirzepatide (Mounjaro / Zepbound) for obesity.

**Markets covered:** US, England (NICE), Scotland (SMC), Canada (CDA), France, Germany, Italy, Spain, Ireland.

## Accounts and saved work

The Workbench now uses Supabase Auth for email/password accounts and PKCE sign-in with Google, Microsoft and Yahoo (Yahoo requires a custom OIDC provider configuration). Usernames are profile handles; password sign-in uses the account email. The HEOR Academy, original training tracks and guided HEOR project workspaces are saved to the signed-in account under Row Level Security. Some other module state remains session-scoped in this first ownership batch. See [docs/account-authentication.md](docs/account-authentication.md) for provider setup, deployment secrets and the shared Supabase project boundary.


## Guided HEOR Project Studios

The five practical Big Projects now open as guided studios with 12 required work products, evidence-register and model-QA expectations, self-review rubric, reviewer feedback, and portable versioned JSON export/import. Completion means all work-product sections have substantive drafts; it is not a quality or competency judgement. Current workspaces are session-scoped, so learners should export JSON to retain work across sessions. See [docs/heor-project-studios.md](docs/heor-project-studios.md).

## HEOR Academy

The Learn navigation now includes a dedicated HEOR Academy with ten-stage graduate and entry-level professional pathways, stable curriculum identifiers, primary/secondary skill-domain tagging, and an interactive diagnostic decision-tree and comparative cohort Markov workbench. The modelling engines validate transition matrices and cohort conservation, apply half-cycle correction, compare strategies using incremental net monetary benefit, and provide an introductory transition-parameter PSA/CEAC. See [docs/heor-academy.md](docs/heor-academy.md) for method assumptions and current limitations. Academy completion is saved to the signed-in account. Account persistence does not itself constitute reviewer-verified mastery.

## Modules

- **Professional Development** – 39 evidence-mapped competencies across the 13 ISPOR HEOR domains, four operational proficiency levels, importance-weighted progress, a gap-based development roadmap ranked by competency importance and proficiency gap, and evidence-gated exposure/demonstration/mastery tracking. Mastery requires a dated, traceable work-product reference, a substantive defence narrative and a passing five-dimension rubric; incomplete claims are surfaced for review. Includes integrated evidence planning, policy provenance review, and a versioned downloadable/restorable portfolio with full schema, competency-ID, rubric, date and proficiency-level validation before any session state is changed.
- **RWE Design Lab** – Target-trial emulation with explicit bias diagnostics plus propensity-score IPTW, augmented inverse-probability weighting (AIPW), fixed-horizon inverse-probability-of-censoring weighting (IPCW), patient-level bootstrap percentile intervals for AIPW and IPCW, unadjusted Kaplan–Meier survival curves with log-rank and restricted mean survival time comparisons, an Aalen–Johansen competing-risk cumulative-incidence analysis for MACE versus non-MACE death with patient-level bootstrap percentile confidence intervals for the unadjusted one-year risk difference, plus a covariate-adjusted Cox proportional-hazards model with Efron tie handling, model-based and patient-level sandwich-robust hazard-ratio intervals with Efron-consistent score residuals, an on-demand patient-level bootstrap percentile interval for the adjusted treatment HR, an exploratory Schoenfeld-residual time-trend screen with Efron tie-adjusted event-time residual scatter plots and a one-degree-of-freedom treatment-by-log-time extended Cox sensitivity with time-specific adjusted hazard ratios, patient-level DFBETA coefficient-influence screening, patient-level martingale and deviance residual plots against the fitted linear predictor, grouped one-year predicted-versus-Kaplan–Meier net-risk calibration, overall calibration-in-the-large and apparent Cox calibration-slope diagnostics, and one-degree-of-freedom quadratic functional-form likelihood-ratio screens for age, HbA1c and visit frequency, a structured target-trial protocol and estimand builder with consistency checks and JSON export, exploratory subgroup-specific AIPW estimates with approximate treatment-by-subgroup Wald contrasts, an interactive missing-outcome sensitivity analysis, and an E-value quantitative bias analysis. It includes stabilised weights, truncation, covariate balance (standardised mean differences), effective sample size, overlap and observation-probability warnings, marginal risk differences, an influence-curve confidence interval, a point-estimate E-value on the risk-ratio scale, arm-specific assumptions for outcomes missing before one year, and extreme assignment bounds. The competing-risk panel reports unadjusted one-year Aalen–Johansen cumulative incidence for MACE and non-MACE death; death is not treated as ordinary censoring. It uses a synthetic competing-death process; the Aalen–Johansen bootstrap interval is unadjusted and does not address confounding. An adjusted Fine–Gray subdistribution-hazard model is also available, with model-based Wald inference, a patient-level bootstrap percentile interval for the treatment sHR, treatment-arm event support, descriptive events-per-coefficient screening, an information-matrix conditioning diagnostic, approximate patient-level DFBETA coefficient-influence screening using weighted score contributions, and an exploratory treatment-by-centred-log-time sensitivity with time-specific sHRs at days 90, 180 and 365. An on-demand patient-level bootstrap refits both proportional and interaction models in each replicate and reports log-scale percentile intervals at all three horizons. A side-by-side estimand comparison explains the distinct interpretations of the cause-specific HR, Fine–Gray sHR, and unadjusted Aalen–Johansen absolute CIF difference; it explicitly warns against comparing their magnitudes or choosing a model by p-value. The Kaplan–Meier panel is an unadjusted cause-specific time-to-event analysis: non-MACE death is censored at death, so its event probability is not the observed cumulative incidence when competing death occurs. The Cox panel adjusts for measured baseline age, sex, HbA1c, prior CVD, visit frequency, and treatment, but remains observational and does not remove unmeasured confounding. It uses model-based Wald intervals and an exploratory Schoenfeld-residual time-trend screen, with an on-demand patient-level bootstrap interval for the treatment HR; it censors non-MACE death for a cause-specific hazard analysis and does not implement time-varying covariates; the quadratic checks are screening diagnostics rather than flexible spline modelling, and further model diagnostics are required. The bootstrap captures patient-sampling variability but does not correct model misspecification, proportional-hazards violations, unmeasured confounding, or informative censoring. The separate Fine–Gray model uses a simplified Breslow partial likelihood and estimated censoring weights; its Wald and bootstrap intervals do not remove model misspecification, unmeasured confounding, or informative censoring. Its treatment-by-log-time sensitivity is a one-degree-of-freedom exploratory screen, not a global proportional-subdistribution-hazards test or an automatic model-selection rule. The DFBETA screen uses the fitted inverse information matrix and treats estimated censoring weights as fixed; its 2/sqrt(n) flag is heuristic and is not a deletion rule or a fully robust variance estimator. The protocol builder checks selected design omissions and inconsistencies (including time-zero alignment, confounding control, adherence, competing events, and missing data) and exports a draft protocol/estimand as JSON; it is not protocol validation or a substitute for expert review. The interaction contrasts compare disjoint subgroup risk differences using an approximate independent-strata standard error and are exploratory, unadjusted for multiplicity, and not confirmatory. The lab distinguishes fixed-horizon observation weighting from time-varying IPCW and explains double-robustness, independent-censoring, missing-not-at-random, and unmeasured-confounding assumptions.
- **Interview Prep Hub** – Eleven timed cases across pharma, consultancy and payer/HTA paths, including rare-disease and oncology/ATMP archetypes, with a preparation timer, model-answer outlines, common pitfalls and a five-part scoring rubric; a question bank of 160 questions, most of them on market access (fundamentals, European and global country systems, US access, launch strategy, negotiation, pricing and contracting) plus modelling, RWE and leadership, tagged Core or Senior with spaced repetition; a scored **Test your knowledge** mock test (random draw, optional timer, self-check against key points, results by category, weak answers sent back for review); progress you can download and reload as JSON.
- **Policy Radar** – A quiz and flashcards on current pricing and HTA policy (US, UK, Germany, France, EU). Questions live in `data/policy_quiz.csv`, each with its source and last-verified date.
- **HTA Comparator** – Same clinical package mapped to 9 different payer systems (status, eligibility, thresholds, restrictions).
- **PICO Evidence Planner** – Outcome-level EU JCA evidence register with population-fit, outcome-maturity and certainty tracking; transparent gap prioritisation, named owners, next actions and an exportable workplan. Priority labels are planning heuristics, not a GRADE assessment.
- **Evidence Synthesis Lab** – PICO Boolean search-strategy drafting, PRISMA-style study-selection arithmetic and anchored ITC comparability triage. The checks support planning and do not prove transitivity or replace a registered protocol.
- **US Coverage & Utilisation Management Lab** – Design formulary tiering and PA/step/reauthorisation criteria, test label alignment and policy conflicts, model initial approvals and appeals, estimate persistent patients and administrative workload/cost, and export a patient-flow CSV. Its segment-level payer economics planner links eligible lives and access to rebates, net price, payer budget, administrative cost and PMPM. Approval, access and rebate rates are editable teaching assumptions.
- **Country Access Pathways** – Nine-market decision-chain explorer separating assessment, pricing, funding and implementation bodies, with market-specific evidence expectations, negotiation mechanics, execution steps, failure modes and a submission/launch readiness checklist. Training map with official starting sources; verify current product and jurisdiction decisions before use.
- **Evidence-to-Submission Workflow** – Claim-level evidence register capturing population, comparator, outcome, effect, certainty and source provenance; duplicate-ID, malformed/insecure URL, invalid/future/stale date, missing-field and verification-status checks; blocking submission-readiness gate for unresolved findings; exportable dossier includes the open quality findings and outstanding sign-offs.
- **Market Sizing & Forecast** – Patient-based funnel (prevalence → diagnosed → treated → eligible → share), uptake curve, price change, persistence and loss of exclusivity; a mental-maths check and a ±20% sensitivity chart showing which drivers matter.
- **Pricing Rules Lab** – Apply four rules: US Medicare negotiation ceiling (eligibility timing; 75/65/40% of non-FAMP), Germany's AMNOG guardrails and confidential-price option, France's EU list-price guarantee by ASMR, and UK VPAG/statutory scheme payments. Each states what it simplifies.
- **Price Threshold & ICER Calculator** – Compare an ICER against country benchmarks, apply NICE's severity modifier (×1.2 / ×1.7 from absolute or proportional QALY shortfall), and solve for the confidential discount and maximum net price that reach each threshold.
- **Cost-Effectiveness Model** – An editable three-state Markov model (progression-free, progressed, dead) with half-cycle correction, discounting, treatment-effect waning, a stopping rule and the threshold price; a tornado diagram; probabilistic sensitivity analysis (cost-effectiveness plane, acceptability curve, EVPI); reference-case discount rates and perspectives for England, Canada, the Netherlands and France with sources; a localisation exercise; and seven payer objections, each tied to a scenario that shows its effect on the ICER. All inputs are illustrative.
- **BIM Simulator** – Interactive near-term budget impact / PMPM with uptake, discounts, and optional cost offsets.
- **ERP Cascade Simulator** – Model external reference pricing domino effects.
- **Launch Readiness & Sequencing** – Integrated market decision planner combining weighted regulatory, HTA evidence, payer coverage, supply, field, medical and data readiness; access-adjusted patient flow; three-year budget impact/PMPM; ERP erosion scenarios; hard launch gates; risk-adjusted market sequencing and CSV export. All inputs are illustrative assumptions, not a forecast or local sign-off.
- **EU JCA & PICO Scoping** – Sourced brief on the EU Joint Clinical Assessment (scope, timelines, first reports) and a simulator: enter Member State PICO requests, see them consolidate, and map your evidence package to find direct evidence, indirect comparisons needed and gaps.
- **Agreement (MEA) Designer** – Payer cost and company revenue for confidential discounts, price-volume caps and outcomes-based deals; multi-year cohort persistence, price growth and payer/company NPV comparisons with downloadable annual cash flows; plus upfront versus outcomes-based annuity structures for one-time therapies. Contract assumptions are illustrative.
- **US Gross-to-Net (channels)** – Channel mix (commercial, Part D, Medicaid, 340B, cash) and channel-specific deductions (PBM rebates, copay support, Part D manufacturer discount 10%/20%, Medicaid basic + inflation rebates, fees) to a mix-weighted net price and reconciled waterfall; input validation rejects invalid WAC, rates and channel shares.
- **Indirect Comparison (Bucher)** – Anchored indirect comparison for hazard, odds or risk ratios, for JCA PICOs your trial did not cover.
- **Payer Negotiation Game** – A five-round game against a payer with a hidden threshold and budget; trade discount, population, budget cap and outcomes conditions; debrief against the best acceptable deal.
- **Critique the Submission** – Two company submissions (obesity cost-effectiveness model, oncology partitioned survival model) with planted flaws and decoys; scored by impact.
- **Payer Objection Simulator** – Rule-based practice for common HTA challenges.

## Evidence and policy data controls

Evidence records must use unique IDs, valid HTTPS source links, strict `YYYY-MM-DD` publication dates and an explicit verification status. Unresolved provenance findings block the submission-readiness gate; the export lists the findings rather than silently presenting the dossier as ready. This is a process-quality control, not scientific validation or confirmation that a cited source supports a claim.

`data/thresholds.csv` classifies values as official threshold ranges, illustrative/non-binding benchmarks, informal references, teaching proxies, reference points or markets without a fixed numeric threshold. Runtime validation prevents a market marked as having no fixed threshold from carrying numeric bounds and prevents records marked fully verified without complete primary-source provenance. A primary-source link still requires claim-level expert review.

## Quick Start

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Design

Shared UI lives in `ma/ui.py`; modules outside `app.py` live in `ma/pages/`. The interface follows the redesign canvas (grouped sidebar, page headers, cards, KPI tiles, status colours). The theme lives in `.streamlit/config.toml` (colours, Inter and Space Grotesk fonts) and one CSS block at the top of `app.py`; small helpers (`page_header`, `section_title`, `tile_html`, `style_status`) keep pages consistent. Styling never changes a calculation: a regression check compares every metric and table before and after design changes.

## Professional development

The Professional Development page uses an original Workbench operationalisation of the 13-domain ISPOR HEOR Competencies Framework. Competency statements are not ISPOR wording and the portfolio is not an ISPOR certification. Exposure, demonstrated competence and mastery are tracked separately; mastery requires traceable work-product evidence, a substantial defence narrative and a five-part rubric. A module visit alone is never evidence of competence. The development roadmap compares self-assessed current and target levels, ranks gaps by level difference × framework importance, and links each gap to its mapped learning module and suggested evidence milestone. Self-assessed levels are planning inputs, not proof of competence.

Integrated evidence plans connect clinical/comparative evidence, economic value and affordability, RWE, patient-centred outcomes, HTA/payer requirements, and delivery governance. Plans and portfolio evidence can be exported as JSON and restored in a later session.

The policy-data quality review audits provenance metadata across thresholds, HTA market status, EU JCA facts and policy quiz datasets. It distinguishes official requirements, indicative benchmarks, systems without a fixed threshold, and illustrative assumptions. A clean metadata row does not prove the policy content is current; primary-source verification remains necessary. The audit gives an explicit teaching proxy precedence over generic teaching-assumption language, while a market with no fixed threshold remains separately classified.

## Policy data

Market status and thresholds live in `data/hta_markets.csv` and `data/thresholds.csv`, and the JCA facts in `data/jca_facts.csv` — not in the code. Every row has:

- `source_title` / `source_url` – where the information comes from
- `status_as_of` – the date the status refers to
- `last_verified` – when someone last checked it against the source
- `verified` – `yes`, `partial` or `no`

The HTA Comparator shows these columns and flags rows that are unverified, only partly verified, or older than 180 days. When you update a row, update `last_verified` at the same time. The app checks on startup that every market is present and that the flags and currencies are valid.

## Currencies

Prices and thresholds are held in each market's local currency (USD, GBP, CAD, EUR) and converted via EUR. Default exchange rates are Banque de France daily parities for 4 Dec 2026; edit them in the sidebar (💱 Exchange rates) to test FX sensitivity.

## ERP rules

The ERP Cascade Simulator uses a per-country rules table (basket + rule + target list price) and a launch order. Defaults are simplified teaching assumptions, not a statement of current law — edit them to match your own research.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite covers currency conversion, the ERP cascade, the cost-effectiveness model (hand-checked first cycle, threshold price, PSA reproducibility, CEAC and EVPI), the policy data files (format, dates, sources, loader validation) and a smoke test that renders every module. Dependencies are pinned in `requirements.txt` / `requirements-dev.txt` for reproducible installs and dependency scanning. Python 3.11+ uses the main pins and Python 3.10 uses fallback pins (Streamlit 1.65, numpy 2.2); every pin has prebuilt wheels for 3.10–3.14. GitHub Actions runs the suite on Python 3.10, 3.11, 3.12, 3.13 and 3.14 for every push and pull request to `main`.

All calculations are transparent and fully editable. Data is illustrative based on public HTA reports (2024–2026) and should be updated with your own research or local sources.


## Integrated market access portfolio planner

The Analyse workspace includes an editable multi-market launch and access scenario planner. It models launch timing, eligible and accessible populations, uptake ramp, patient persistence, annual list-price growth, rebates, payer administration costs, local-currency annual cash flows, and discounted payer-cost and manufacturer-receipt proxies. Outputs remain separated by currency; all defaults are illustrative assumptions and the engine explicitly documents excluded gross-to-net items and forecasting limitations.


## HTA committee response tracker

The Practise workspace includes a committee objection log for recording questions, impact, accountable owner, due date, response text, evidence-register IDs and resolution rationale. It flags overdue and unresolved high-impact items, validates evidence references and exports a Markdown response log. Workflow readiness is administrative only and does not establish scientific adequacy or predict committee acceptance.


## Saved modelling workspaces
CEA, Markov, PSA and Budget Impact scenarios support account-owned save/reopen/recalculate, rename, duplicate, delete and JSON import/export (guests remain session-only).

All four modelling screens—CEA, Markov, PSA and BIM—support named, versioned scenario workspaces with account-owned save/reopen/recalculate/rename/duplicate/delete and portable JSON import/export. Each workspace stores editable inputs, assumptions and source notes; outputs are recalculated when reopened. Guests retain temporary session-only workspaces and can export JSON. See [docs/modelling-workspaces.md](docs/modelling-workspaces.md).


### Model validation and probabilistic uncertainty

The PSA engine validates parameter distributions and simulated outputs, uses explicit uncertainty assumptions (rather than fixed draws), reports Monte Carlo precision, and records the random seed. Markov model inputs include additional integrity checks. Teaching distributions remain illustrative and require evidence-based replacement and correlation assessment before HTA submission. See [model validation and PSA documentation](docs/model-validation-and-psa.md).


## Oncology partitioned survival model

The Analyse navigation now includes an interactive oncology partitioned-survival cost-effectiveness model. It derives progression-free, progressed-disease and dead occupancy from PFS and OS curves, models time on treatment separately, supports exponential/Weibull/Gompertz/lognormal curves, and calculates discounted costs, QALYs, ICER and incremental NMB. A digitised-KM coordinate calibration utility is included with explicit methodological caveats. This is a deterministic teaching model; it does not yet propagate parameter or model-selection uncertainty. See [partitioned-survival model documentation](docs/partitioned-survival-model.md).


## Oncology partitioned-survival modelling

The Analyse navigation includes a partitioned-survival cost-effectiveness model with exponential, Weibull, Gompertz and lognormal OS/PFS/ToT curves, digitised KM coordinate calibration, state-based costs and utilities, and discounted life-year/QALY/ICER/NMB outputs. It supports account-owned saved scenarios and an optional parameter-only survival PSA with reproducible draws and explicit invalid-draw reporting. The PSA is exploratory: it does not estimate joint covariance, model-family uncertainty or structural uncertainty. See [docs/partitioned-survival-model.md](docs/partitioned-survival-model.md).


## Advanced survival fitting and validation

The oncology partitioned-survival module now supports de-identified right-censored
IPD fitting for exponential and Weibull models, optional delayed entry, likelihood
and AIC/BIC comparison, and correlated log-parameter uncertainty draws when the
observed information is estimable. A CSV upload interface exposes this workflow.
These are conditional model diagnostics—not proof of extrapolation validity or
a substitute for external validation. See
[advanced survival validation](docs/advanced-survival-validation.md).


The partitioned-survival model also includes expected post-progression subsequent-therapy exposure/costs and treatment-related adverse-event costs/QALY losses. These are transparent simplified expected-value inputs; they do not adjust survival for treatment switching or model event-level severity and timing. See [partitioned-survival model documentation](docs/partitioned-survival-model.md).


### Survival model-family and structural uncertainty

The oncology PSM now compares explicit alternative OS/PFS curve structures
using transparent scenario weights and reports weighted incremental cost,
QALYs, NMB and cost-effectiveness probability. Weights are user judgements,
not posterior probabilities or fit-statistic-derived values; the weighted
scenario range is not a confidence interval. Costs, utilities and other
structural assumptions remain fixed. See
[partitioned-survival model documentation](docs/partitioned-survival-model.md).


### Joint oncology survival uncertainty

The oncology PSM can combine explicit model-family scenario weights with within-scenario correlated log-parameter draws for exponential and Weibull OS/PFS curves. It reports weighted economic outcomes and NMB simulation percentiles while keeping non-survival assumptions fixed; see [joint survival uncertainty documentation](docs/joint-survival-uncertainty.md) for covariance requirements and limitations.


The oncology PSM also transfers exponential/Weibull censored-IPD fits and observed-information covariance directly into structural scenarios for joint PSA; see [advanced survival validation](docs/advanced-survival-validation.md).


### Mixture-cure survival modelling

The oncology partitioned-survival model and survival-estimands explorer support
an explicit mixture-cure Weibull curve for scenarios with a long-term
event-free fraction. The fraction is a user assumption, not an inferred
biological cure rate; see [the PSM methodology notes](docs/partitioned-survival-model.md).


### Competing-risks analysis

A reusable Aalen-Johansen engine estimates cause-specific cumulative-incidence functions from right-censored individual patient data, with event-free survival, risk sets, event counts and optional reproducible patient-level bootstrap intervals. This avoids treating a competing event as ordinary censoring when estimating absolute event probabilities. It is a non-parametric descriptive estimator, not a causal model or extrapolation; see [competing-risks documentation](docs/competing-risks.md).


### Interactive competing-risks workbench

The Analyse navigation includes an Aalen–Johansen competing-risks page for de-identified right-censored IPD. Upload `follow_up_years` and `event_type` (0 = censoring; positive integer codes = mutually exclusive causes), label causes, select evaluation times and optionally calculate reproducible patient-level bootstrap percentile intervals. The page reports event-free survival, cause-specific cumulative incidence and event counts. It assumes independent right-censoring and does not provide regression, causal inference or extrapolation; uploaded patient data are not persisted. See [competing-risks workbench documentation](docs/competing-risks-workbench.md).


### Comparative competing-risks analysis

A two-cohort Aalen–Johansen comparison reports cause-specific cumulative incidence by arm, absolute risk differences, risk ratios and optional stratified patient-bootstrap intervals. This is an unadjusted descriptive comparison, not a causal treatment-effect estimator. See [comparative competing-risks documentation](docs/comparative-competing-risks.md).


### Covariate-adjusted competing-risks regression

The Analyse navigation includes an upload-driven Fine–Gray regression workbench for de-identified right-censored IPD. It accepts a binary treatment, numeric baseline covariates and event codes (0=censoring, 1=event of interest, 2=competing event), and reports adjusted subdistribution hazard ratios alongside model-standardized absolute cumulative-incidence risks and risk differences. This is an educational weighted-Breslow implementation; it is not causal proof or a validated clinical analysis package. See [adjusted competing-risks documentation](docs/adjusted-competing-risks.md).

## Multi-state economic modelling

The Analyse navigation includes a continuous-time multi-state cohort model. It accepts a validated transition-intensity generator matrix, converts it to cycle transition probabilities using uniformization, and reports state occupancy, state-years, discounted costs/QALYs and one-off transition costs with explicit half-cycle and discounting conventions. It is a transparent cohort scenario engine; transition intensities are user-specified rather than fitted from IPD, and parameter uncertainty is not yet propagated. See [docs/multistate-model.md](docs/multistate-model.md). A comparative transition-intensity PSA is also available, with user-specified lognormal CV assumptions, reproducible simulation draws, incremental NMB and cost-effectiveness probability; it currently varies transition intensities only.
