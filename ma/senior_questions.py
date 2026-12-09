"""Senior-level interview questions (50), supplied by the user, with model-answer key points.

Key points are written for this app as practice guidance: what a strong answer
covers, not a script and not quotes from any agency. Where a point names a
guidance document, check the current version before relying on it.

Tuple format matches ma.interview.QUESTIONS: (id, category, paths, question, key points).
"""
P, C, H = "Pharma", "Consultancy", "Payer / HTA"
ALL = [P, C, H]

MODEL = "Modelling & methods"
HTA = "HTA strategy"
PRICE = "Pricing & contracting"
RWE = "RWE & evidence planning"
LEAD = "Leadership"

SENIOR_QUESTIONS = [
    # ---------- 1. Economic modelling & HEOR methodology ----------
    ("s01-model-choice", MODEL, ALL,
     "How do you decide between a Markov cohort model, a partitioned survival model (PSM) and a discrete event "
     "simulation (DES) for a late-stage oncology or rare disease asset?",
     ["Start from the decision problem and the disease: which events and pathways drive costs and outcomes.",
      "PSM: standard in oncology when PFS and OS are mature; transparent, but it does not model transitions, so "
      "extrapolations can be inconsistent (e.g. PFS crossing OS).",
      "Markov / state transition: when transitions or sequences matter and you need to vary them; memoryless "
      "unless you add tunnel states or time dependency.",
      "DES: when patient history, competing events or resource constraints matter; more data-hungry and harder "
      "for reviewers to check.",
      "Check what the target agencies have accepted before; consider a PSM base case with a state-transition "
      "model as validation."]),
    ("s02-immature-os", MODEL, ALL,
     "How do you handle immature overall survival (OS) data from a Phase III trial when extrapolating long-term "
     "survival for an HTA submission?",
     ["Be explicit about maturity (events, median reached or not) and how much of the QALY gain is extrapolated.",
      "Fit a range of parametric and flexible models; judge them on clinical plausibility and external data "
      "(registries, longer follow-up of earlier trials, general-population mortality), not fit alone.",
      "Consider treatment-switching adjustment if crossover occurred, and the effect of the curves converging.",
      "Present scenarios and, if uncertainty stays large, propose data collection (e.g. managed access) and a "
      "planned data cut."]),
    ("s03-curve-selection", MODEL, ALL,
     "What criteria do you use to select the best-fitting parametric survival distribution beyond AIC/BIC?",
     ["Visual fit to Kaplan-Meier, especially the tail, and the shape of the observed hazard over time.",
      "Clinical plausibility of long-term survival, validated with clinicians and external data.",
      "Consistency between arms (same family unless justified) and between endpoints (PFS below OS).",
      "Proportional-hazards checks (log-cumulative hazard, Schoenfeld residuals) to decide on joint or "
      "separate models; flexible models (splines) when hazards are complex.",
      "NICE DSU Technical Support Document 14 sets out a widely used process; check for later DSU updates."]),
    ("s04-bim-credible", MODEL, [P, C, H],
     "Walk through how you design and validate a budget impact model so a sceptical payer finds the "
     "epidemiology and market-share assumptions credible.",
     ["Payer perspective, short horizon (typically 3–5 years), the payer's own population and prices.",
      "Epidemiology from local sources, triangulated; show the funnel from population to treated patients.",
      "Market share: displacement of named comparators, uptake curve, with analogues for similar launches.",
      "Keep it simple and editable so the payer can enter their own numbers; include only offsets that occur "
      "within the horizon.",
      "Validate: face validity with payers, cross-check against claims or sales data, scenarios on uptake."]),
    ("s05-uncertainty", MODEL, ALL,
     "How do you characterise and communicate structural, parameter and methodological uncertainty using "
     "deterministic and probabilistic sensitivity analyses?",
     ["Parameter uncertainty: PSA with distributions that match the data (beta, gamma, log-normal); report the "
      "CEAC and the probability cost-effective, not just the point ICER.",
      "Key drivers: one-way DSA and a tornado, plus threshold analyses (what value flips the decision).",
      "Structural uncertainty: scenarios on extrapolation, waning, model type; PSA does not capture it.",
      "Methodological: discount rate, perspective, time horizon as scenarios.",
      "Communicate the decision risk: which uncertainty matters and what data would resolve it (EVPI)."]),
    ("s06-maic-stc", MODEL, [P, H],
     "When a network meta-analysis violates transitivity or the network is disconnected, how do you justify "
     "and execute an unanchored MAIC or STC?",
     ["First show why an anchored comparison is not possible or credible; anchored adjustment is preferred.",
      "Unanchored MAIC/STC assumes all prognostic factors and effect modifiers are measured and adjusted for, "
      "which is a strong assumption; say so.",
      "Select covariates with clinical input before analysis; report effective sample size after weighting.",
      "Quantify residual bias where possible and run sensitivity analyses on covariate sets.",
      "NICE DSU Technical Support Document 18 describes these methods and their limits."]),
    ("s07-mapping", MODEL, [P, H],
     "How do you map disease-specific instruments (e.g. EORTC QLQ-C30 or PASI) to EQ-5D when utilities were "
     "not collected in the pivotal trial?",
     ["Search for published mapping algorithms first; judge them on population similarity and validation.",
      "If developing one: suitable dataset with both instruments, appropriate model types (e.g. response "
      "mapping or mixture models), out-of-sample validation.",
      "Watch for poor prediction at the extremes and regression to the mean.",
      "Use the value set the agency requires; check its current position on EQ-5D-5L versus 3L.",
      "NICE DSU Technical Support Document 10 covers mapping; present literature utilities as a scenario."]),
    ("s08-societal", MODEL, [P, C, H],
     "What are the biggest pitfalls when adding societal perspectives, such as caregiver burden and "
     "productivity, to models for HTA bodies that focus on direct healthcare costs?",
     ["Putting them in the base case where the reference case excludes them; keep them as a scenario unless "
      "the agency's perspective is societal (e.g. the Netherlands).",
      "Double counting (e.g. productivity in both costs and utilities).",
      "Weak data and method choice (human capital versus friction cost) that drive large results.",
      "Equity concerns: productivity gains favour working-age populations.",
      "Carer QALYs: include only where the agency allows and evidence is robust."]),
    ("s09-adaptation-qc", MODEL, [P, C],
     "How do you ensure transparency and quality control when adapting a global core model for local "
     "affiliates?",
     ["Build the global model for adaptation: clear input sheets, switches for local settings, documentation.",
      "Adaptation guide stating what must change locally (comparator, costs, discounting, perspective, value "
      "set, mortality) and what should not (relative effects, structure) without approval.",
      "Version control and a change log; technical QC (double programming or checklists such as TECH-VER) "
      "and face validity with local clinicians.",
      "Central review before submission so global and local messages stay consistent."]),
    ("s10-price-not-supported", MODEL, [P, C],
     "Describe a situation where an economic model did not support the commercial team's desired price. How "
     "did you reframe the value story or find subgroups where the asset was cost-effective?",
     ["Behavioural: use STAR and give real numbers or ranges you can share.",
      "Show you protected the model's integrity: no tuning of assumptions to reach a price.",
      "Options: clinically justified subgroups (biomarker, severity, line of therapy), a different "
      "comparator position, an agreement that addresses the key uncertainty, or a lower launch price.",
      "End with the outcome and what you would do differently; interviewers listen for courage and influence."]),

    # ---------- 2. HTA strategy & payer archetypes ----------
    ("s11-archetypes", HTA, ALL,
     "Contrast the evidence expectations and decision drivers of a clinical-benefit agency (G-BA/IQWiG, HAS) "
     "with a cost-utility agency (NICE, CDA-AMC).",
     ["Clinical-benefit: added benefit versus a defined comparator on patient-relevant endpoints; the rating "
      "drives price negotiation, not a cost-per-QALY threshold.",
      "Cost-utility: QALYs and an ICER against a threshold; price is the lever that makes the case.",
      "Germany: strict comparator and endpoint rules, subgroups, little weight on surrogates.",
      "France: SMR for reimbursement, ASMR for price; an efficiency opinion for some products.",
      "Implication: one evidence package, different arguments; design trials and ITCs with both in mind."]),
    ("s12-jca-pico", HTA, ALL,
     "How does the EU Joint Clinical Assessment change PICO scoping and global evidence planning before EMA "
     "filing?",
     ["PICOs come from all Member States and are consolidated; expect several comparators and subgroups.",
      "Anticipate them years ahead: simulate likely PICOs, plan ITCs for comparators not in the trial.",
      "Tight timeline after scoping, so analyses must be largely ready before filing.",
      "JCA is clinical only; national bodies still decide value and price, and must take the report into "
      "account.",
      "Use joint scientific consultation where available to align trial design."]),
    ("s13-local-comparator", HTA, ALL,
     "An HTA agency insists on a local standard-of-care comparator that was not in your global Phase III "
     "trial. How do you close the gap?",
     ["Check whether an anchored indirect comparison (Bucher or NMA) through a common comparator is possible.",
      "If not, a population-adjusted comparison (MAIC/STC) with its assumptions stated.",
      "Real-world comparative evidence or an external control, with bias handled explicitly.",
      "Clinical argument that the comparators are similar, supported by evidence, as a last resort.",
      "Prevention: map likely comparators early and build them into trial design or the ITC plan."]),
    ("s14-advice-vs-committee", HTA, [P, H],
     "How do you prepare a team for HTA scientific advice versus a formal appraisal committee meeting?",
     ["Scientific advice: early, questions-led; bring specific design questions and be open to changing "
      "the plan.",
      "Committee: defend the submission; anticipate the review group's critique and the committee's concerns.",
      "Rehearse with mock committees; assign who answers which topic; keep answers short and factual.",
      "Know which issues you can concede and which commercial offers are possible."]),
    ("s15-gvd", HTA, [P, C],
     "What makes a Global Value Dossier actionable for local market access teams rather than a static "
     "literature repository?",
     ["Organised around the value story and payer questions, not around the literature.",
      "Objection handlers and evidence gaps stated openly, with what is being done about them.",
      "Modular content that maps to local submission templates and archetypes.",
      "Kept current with each data cut; owners and a version history.",
      "Linked to the global model and the ITCs, so numbers match across materials."]),
    ("s16-amcp-pbm-idn", HTA, [P, C],
     "How do you tailor an AMCP dossier and payer value deck for a US national PBM versus a regional "
     "integrated delivery network (IDN)?",
     ["The AMCP Format sets the structure; tailor emphasis and models, not the facts.",
      "PBM: formulary position, rebates, utilisation management, total plan cost, competitive class dynamics.",
      "IDN: care pathways, site of care, total cost of care, operational impact, outcomes for their population.",
      "Use the customer's own data where possible (budget impact with their membership).",
      "Stay within the rules on healthcare economic information shared with payers."]),
    ("s17-cgt-durability", HTA, ALL,
     "For a cell or gene therapy with a high upfront cost, how do you address payer concerns about durability "
     "and short-term budget shock?",
     ["Durability: present long-term follow-up, mechanism, and conservative waning scenarios.",
      "Budget shock: annuity or instalment payments, outcomes-based payments tied to durability, caps.",
      "Implementation: specialised centres, eligibility criteria, data collection through registries.",
      "In the US, multi-payer and government models exist (e.g. CMS's Cell and Gene Therapy Access Model); "
      "check the current status.",
      "Discounting matters: a lower discount rate favours one-time therapies, which agencies debate."]),
    ("s18-surrogates", HTA, ALL,
     "How do you defend a premium value proposition when the pivotal trial relies on surrogate endpoints?",
     ["Show evidence of surrogacy: biological plausibility, individual-level association, and trial-level "
      "association between effects on the surrogate and on the final outcome.",
      "Be careful: agencies differ in acceptance (Germany tends to be strict).",
      "Model the link transparently with uncertainty; present scenarios with a weaker association.",
      "Offer confirmatory data plans or an outcomes-based agreement to share the risk."]),
    ("s19-negative-recommendation", HTA, [P, C],
     "Describe an HTA submission that ended in a negative or restricted recommendation. What went wrong and "
     "how did you lead the resubmission or appeal?",
     ["Behavioural: STAR; own your part without blaming the agency.",
      "Diagnose: evidence gap, comparator mismatch, model assumptions, or price.",
      "Actions: new analyses, new data cut, revised commercial offer, patient and clinician input.",
      "Know the difference between an appeal (process or reasonableness grounds) and a resubmission "
      "(new evidence or offer).",
      "Lesson learned and how you changed the process for the next asset."]),
    ("s20-pros-patients", HTA, ALL,
     "How do you make patient-reported outcomes and patient advocacy insights carry weight in HTA "
     "submissions?",
     ["PROs: validated instruments, pre-specified endpoints, adequate completion, and meaningful change "
      "thresholds; avoid post-hoc fishing.",
      "Link PROs to utilities or to outcomes the committee values.",
      "Patient groups submit independently; support their capacity without scripting them.",
      "Qualitative evidence on unmet need and what matters to patients, including aspects QALYs miss."]),

    # ---------- 3. Pricing, reimbursement & contracting ----------
    ("s21-erp-sequence", PRICE, [P, C],
     "How do you design a global launch sequence to minimise value erosion from external reference pricing "
     "cascades?",
     ["Map which countries reference which (baskets and rules) and when prices are revised.",
      "Launch first where list prices are higher and set freely; delay low-price referenced markets.",
      "Set a price corridor; use confidential discounts so list prices stay within it.",
      "Weigh delay against patient access, lost revenue and reputational risk; some markets need early "
      "launch for policy reasons.",
      "Factor in US prices linked to international prices where such policies apply; check current rules."]),
    ("s22-discount-vs-mea", PRICE, ALL,
     "When would you recommend a simple confidential discount versus an outcomes-based managed entry "
     "agreement?",
     ["Simple discount when the issue is price, not uncertainty; payers usually prefer simplicity.",
      "Outcomes-based when the key uncertainty is an outcome that can be measured reliably, soon and cheaply.",
      "Consider the administrative burden and data infrastructure on both sides.",
      "Financial schemes (caps, price-volume) when the problem is budget impact."]),
    ("s23-mea-failure", PRICE, ALL,
     "What operational, data and legal hurdles often cause risk-sharing contracts to fail in practice?",
     ["Outcome definitions that are ambiguous or not captured in routine data.",
      "No data infrastructure, or high cost of collecting and verifying data.",
      "Patient privacy and data-sharing rules; contract and procurement law limits.",
      "Long time to outcome versus budget cycles and staff turnover.",
      "Disputes over attribution, adherence and who pays for administration."]),
    ("s24-price-volume", PRICE, [P, C, H],
     "How do you structure a price-volume agreement or expenditure cap for a budget-constrained Ministry of "
     "Health without sacrificing long-term net price?",
     ["Protect the list price; give value through volume-based rebates or caps instead of a list cut.",
      "Base the cap on a credible forecast; agree how it changes with new indications or population growth.",
      "Tiered rebates above the cap, with a time limit and review points.",
      "Watch interactions: referencing of net prices if disclosed, and other markets' clauses."]),
    ("s25-ira-launch", PRICE, [P, C],
     "In the US, how do Medicare drug price negotiation and inflation rebates influence launch pricing and "
     "indication sequencing?",
     ["Negotiation eligibility depends on time since approval (7 years small molecules, 11 biologics), so "
      "the revenue window is shorter, especially for small molecules.",
      "Later indications may come after a negotiated price applies, which changes sequencing decisions.",
      "Inflation rebates penalise price increases above inflation, which may push companies towards higher "
      "launch prices rather than later increases.",
      "Orphan exclusions and other rules affect strategy; check the current CMS guidance."]),
    ("s26-indication-pricing", PRICE, [P, C],
     "How do you price a drug that launches in a small, high-value orphan population and later expands into a "
     "large chronic population?",
     ["Single list price across indications in most markets, so the first price constrains later ones.",
      "Options: indication-specific confidential discounts, weighted average pricing, different brands or "
      "formulations where legitimate.",
      "Model the blended price and volume at each launch; agree the strategy before the first launch.",
      "Know which markets allow indication-based pricing and which reference across indications."]),
    ("s27-um-criteria", PRICE, [P, C],
     "What strategies do you use to counter restrictive utilisation management (step therapy, narrow prior "
     "authorisation) without eroding gross-to-net?",
     ["Evidence for the restricted population: subgroup data, real-world outcomes, guideline positions.",
      "Simplify prior authorisation with clear criteria and support services.",
      "Contract for access terms (fewer edits) rather than deeper rebates alone.",
      "Track pull-through and abandonment to target where restrictions hurt most."]),
    ("s28-copay-bridge", PRICE, [P, C],
     "How do you evaluate whether a quick-start, bridge or copay assistance programme is solving an access "
     "bottleneck or masking a formulary problem?",
     ["Measure conversion from free or bridge supply to paid, reimbursed therapy over time.",
      "Look at denial reasons and time to approval; if bridge use stays high, coverage is the problem.",
      "Cost per converted patient and gross-to-net impact.",
      "Compliance: rules on government beneficiaries and accumulator or maximiser programmes."]),
    ("s29-gtn-alignment", PRICE, [P, C],
     "How do you align gross-to-net forecasting assumptions between Finance, Commercial Pricing and Market "
     "Access before launch?",
     ["One shared assumptions book: channel mix, rebates by channel, statutory discounts, copay, fees.",
      "Scenario ranges agreed jointly, with owners for each assumption.",
      "Link to the contracting strategy and access targets so revenue and access plans match.",
      "Regular reconciliation against actuals after launch."]),
    ("s30-competitor-shock", PRICE, [P, C],
     "A competitor enters with a biosimilar or aggressive rebates six months before your launch. How do you "
     "stress-test and adjust your pricing corridor?",
     ["Re-run price-volume and access scenarios with the new reference point.",
      "Re-check cost-effectiveness and budget impact against the new comparator price.",
      "Consider differentiation (evidence, subgroups, service) before matching price.",
      "Re-assess the launch sequence and the corridor floor; agree walk-away points."]),

    # ---------- 4. RWE & integrated evidence planning ----------
    ("s31-iep", RWE, [P, C],
     "How do you design an Integrated Evidence Plan from Phase II so that trials, RWE and HEOR studies "
     "reinforce each other?",
     ["Start from the value story and the payer questions per market; list the evidence each needs.",
      "Gap analysis: what the trials will and will not answer (comparators, endpoints, duration, population).",
      "Assign each gap to a study type (trial design change, RWE, ITC, utility study) with timing.",
      "Cross-functional governance with Clinical, Medical, Regulatory and Access; revisit at each milestone."]),
    ("s32-rwd-fit", RWE, ALL,
     "What makes a real-world data source fit for purpose for an HTA submission versus a post-marketing safety "
     "commitment?",
     ["HTA: comparative effectiveness needs reliable exposure, outcomes and confounders, a relevant "
      "population and comparators, and enough follow-up.",
      "Safety: capture of rare events, large size, coding validity for adverse events.",
      "Assess provenance, completeness, linkage and representativeness; document it (e.g. a structured "
      "data suitability assessment such as in NICE's real-world evidence framework)."]),
    ("s33-external-control", RWE, ALL,
     "How do you mitigate selection bias, unmeasured confounding and immortal time bias when using an external "
     "control arm for a single-arm trial?",
     ["Emulate the target trial: same eligibility, index date and outcome definitions.",
      "Align time zero to avoid immortal time bias.",
      "Adjust for measured confounders (propensity scores, weighting); report balance.",
      "Quantitative bias analysis for unmeasured confounding (e.g. E-values) and sensitivity analyses.",
      "Pre-register the protocol and analysis plan."]),
    ("s34-rwe-for-bim", RWE, [P, C],
     "How do you generate real-world treatment patterns, persistence and resource use to populate a pre-launch "
     "budget impact model?",
     ["Claims or EHR data for current treatment lines, sequencing, duration and switching.",
      "Persistence curves for the comparator class as an analogue.",
      "Resource use and unit costs by disease stage; validate with clinicians.",
      "State limitations (coding, missing data) and use scenarios."]),
    ("s35-rwe-trust", RWE, ALL,
     "What design principles and transparency standards do you enforce so payers trust industry-sponsored "
     "RWE?",
     ["Pre-registration of protocol and analysis plan before looking at outcomes.",
      "A structured protocol template (e.g. HARPER, from the joint ISPOR-ISPE task force).",
      "Target trial emulation, clear handling of bias, and full reporting of all analyses.",
      "Independent or academic involvement, and sharing code or data where possible."]),
    ("s36-rwe-overturn", RWE, [P, H],
     "How do you use real-world evidence after launch to overturn an initial HTA restriction or expand "
     "reimbursement?",
     ["Agree upfront with the agency what data would resolve the uncertainty (managed access or "
      "coverage-with-evidence schemes).",
      "Design the study to answer that question with the agreed outcomes and comparators.",
      "Combine with longer trial follow-up; update the model and the commercial offer.",
      "Timing: plan the reassessment date and the data cut together."]),
    ("s37-boi-prioritise", RWE, [P, C],
     "When affiliates request country burden-of-illness studies, how do you prioritise funding and standardise "
     "protocols?",
     ["Prioritise by revenue at stake, evidence gap severity, and whether local data is actually required.",
      "Core protocol with local modules; shared outcome definitions and analysis plan.",
      "Use multi-country designs or existing studies where they meet local needs.",
      "Central review for quality and consistency."]),
    ("s38-linked-data", RWE, [P, C],
     "How have you used linked clinical-genomic or specialty pharmacy datasets to show real-world comparative "
     "effectiveness?",
     ["Behavioural/technical: give a concrete example with the question, data source and result.",
      "Explain linkage quality, selection into the dataset and biomarker testing patterns.",
      "Handle confounding by indication and small samples; state limitations.",
      "Show how the result was used (submission, guideline, contract)."]),
    ("s39-rwe-governance", RWE, [P],
     "What governance do you put in place with external academics or CROs on RWE publications to ensure "
     "independence and timely delivery?",
     ["Contracts stating publication rights, authorship criteria and timelines.",
      "Steering committee and a pre-agreed statistical analysis plan.",
      "Data access rules and compliance with privacy law.",
      "Milestones and escalation paths; transparency about funding and sponsor role."]),
    ("s40-ai-vendors", RWE, [P, C],
     "How do you evaluate AI or machine-learning vendors that claim to extract endpoints from unstructured EHR "
     "data for HEOR studies?",
     ["Ask for validation against manual chart review: sensitivity, specificity, by subgroup and site.",
      "Transparency of methods, versioning and audit trails; reproducibility.",
      "Data privacy, security and data provenance.",
      "Start with a pilot on a known question; check whether agencies have accepted similar outputs."]),

    # ---------- 5. Senior leadership, influence & governance ----------
    ("s41-influence-clinical", LEAD, [P],
     "How do you influence Clinical Development to include health economic endpoints, appropriate comparators "
     "and longer follow-up when that adds cost and time?",
     ["Quantify the value: revenue or access at risk without the evidence, versus the added trial cost.",
      "Bring payer and HTA advice as evidence, not opinion.",
      "Offer alternatives: substudies, PRO modules, extension studies, RWE.",
      "Escalate through governance with a clear recommendation."]),
    ("s42-align-functions", LEAD, [P],
     "How do you align conflicting priorities among Commercial, Medical Affairs, Regulatory and Market Access "
     "during launch readiness?",
     ["Shared launch objectives and a single integrated plan with decision rights.",
      "Make trade-offs explicit with data (access, revenue, timing).",
      "Regular forums and escalation paths; document decisions.",
      "Behavioural example with a concrete conflict and how it was resolved."]),
    ("s43-pie", LEAD, [P],
     "How do you structure pre-approval information exchange and payer scientific engagement within legal and "
     "regulatory boundaries?",
     ["Follow the applicable framework: in the US, FDA guidance on communications with payers and healthcare "
      "economic information; elsewhere, national law and industry codes.",
      "Non-promotional, balanced content; approved by Legal, Medical and Regulatory.",
      "Right audience (payers and formulary committees, not prescribers) and documented interactions.",
      "Train teams and keep records; check current rules as they change."]),
    ("s44-budget-allocation", LEAD, [P],
     "Tell me about managing a multi-million HEOR and market access budget across pipeline and in-line brands. "
     "How did you make trade-offs?",
     ["Behavioural: STAR with scale, but only figures you can share.",
      "Criteria: value at stake, evidence gap severity, timing to decisions, probability of success.",
      "Portfolio view; reserve for unplanned needs (e.g. JCA PICOs, HTA requests).",
      "How you communicated the decisions and handled pushback."]),
    ("s45-explain-executives", LEAD, ALL,
     "How do you communicate complex economic concepts such as ICERs or survival uncertainty to non-technical "
     "executives?",
     ["Lead with the decision and the implication (price, access, risk), then the method.",
      "Translate into business terms: probability of a positive recommendation, price at which it works.",
      "One clear chart (e.g. range of plausible outcomes) rather than tables.",
      "Be honest about uncertainty and what would reduce it."]),
    ("s46-recovery", LEAD, [P, C],
     "Describe a high-stakes project or HTA submission that went off track. How did you diagnose the risk, "
     "realign stakeholders and recover?",
     ["Behavioural: STAR; show early detection and ownership.",
      "Diagnosis: scope, data, resources or alignment.",
      "Actions: re-plan, reprioritise, communicate early with leadership and the agency.",
      "Result and lesson learned."]),
    ("s47-field-teams", LEAD, [P],
     "How do you train field medical and field access teams to use HEOR tools without overstating model "
     "claims?",
     ["Clear rules on what each audience may see and which claims are approved.",
      "Training on how to explain inputs and limitations, and when to defer to HEOR.",
      "Locked or interactive tools with approved scenarios only.",
      "Monitor use and feedback; update materials with new data."]),
    ("s48-launch-kpis", LEAD, [P, C],
     "Which KPIs do you use in the first 12 months after launch to judge whether the access strategy is "
     "working?",
     ["Coverage: lives covered, formulary positions, time to reimbursement by market.",
      "Quality of access: restrictions, prior authorisation approval rates, time to therapy.",
      "Patient flow: new patient starts, abandonment, persistence.",
      "Net price realisation versus plan; HTA outcomes versus targets."]),
    ("s49-team", LEAD, [P, C],
     "How do you build, mentor and retain a high-performing team of health economists and access strategists "
     "when modelling talent is scarce?",
     ["Clear career paths for technical experts as well as managers.",
      "Mentoring, training, and exposure to real decisions and senior stakeholders.",
      "Balance in-house capability with vendors; build reusable tools.",
      "Recognition and interesting work; example of developing someone."]),
    ("s50-future-reform", LEAD, ALL,
     "Over the next three to five years, which healthcare policy or HTA reform will most disrupt how companies "
     "prove value, and how would you prepare the organisation?",
     ["Pick one and justify it: e.g. the EU JCA expanding to more medicines, US Medicare negotiation and "
      "international price links, or changes to agency methods.",
      "Explain the mechanism: what evidence or price decisions change and when.",
      "Preparation: capabilities, earlier evidence planning, scenario planning for pricing.",
      "Policies change quickly; check the latest position before the interview."]),
]
