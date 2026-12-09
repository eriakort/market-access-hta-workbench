"""Critique the Submission: find the planted problems in a company's evidence package.

Each scenario lists candidate issues. Some are real problems planted in the summary (with an
impact rating); others are decoys that are fine as described. Scoring: +3 / +2 / +1 for finding a
high / medium / low impact issue, −1 for flagging a decoy.
"""

POINTS = {"High": 3, "Medium": 2, "Low": 1}
DECOY_PENALTY = -1

SCENARIOS = [
    {
        "id": "obesity-cea",
        "title": "Obesity medicine: company cost-effectiveness model",
        "summary": [
            "Population: adults with BMI ≥30 and at least one weight-related comorbidity.",
            "Comparator: diet and exercise advice only.",
            "Model: Markov cohort, lifetime horizon, 3.5% discount rate for costs and QALYs.",
            "Treatment effect: weight loss from the 72-week trial is assumed to be maintained for life, "
            "including after patients stop treatment.",
            "Discontinuation: not modelled; all patients are assumed to stay on treatment.",
            "Utilities: EQ-5D collected in the trial, valued with the UK tariff.",
            "Comorbidity events: diabetes and cardiovascular events from published risk equations.",
            "Base-case ICER: £24,000 per QALY; probabilistic analysis with 1,000 iterations.",
        ],
        "issues": [
            ("lifelong-effect", "Benefit assumed to last for life after stopping treatment", True, "High",
             "Weight regain after stopping is well documented; ask for waning and regain scenarios."),
            ("comparator", "Comparator omits other licensed obesity medicines", True, "High",
             "If other medicines are in the scope, they must be compared, likely by indirect comparison."),
            ("no-discontinuation", "Discontinuation not modelled", True, "Medium",
             "Real-world persistence is far below 100%; this distorts both costs and benefits."),
            ("utility-double-count", "Utility gains may be double-counted", True, "Low",
             "Gains from weight loss and from avoided comorbidity events may overlap: check that event decrements "
             "are not already captured in the BMI-based utility."),
            ("discount-rate", "3.5% discount rate is inappropriate", False, None,
             "3.5% is the NICE reference case rate."),
            ("tariff", "EQ-5D valued with the UK tariff", False, None, "That is appropriate for a UK submission."),
            ("psa", "1,000 PSA iterations are too few", False, None,
             "1,000 is common; check convergence, but it is not a planted flaw."),
            ("risk-equations", "Using published risk equations for comorbidity events", False, None,
             "Standard practice; scrutinise their population fit, but using them is not a flaw."),
        ],
    },
    {
        "id": "onc-psm",
        "title": "Oncology medicine: partitioned survival model",
        "summary": [
            "Population: second-line metastatic disease after platinum chemotherapy.",
            "Comparator: docetaxel (the pivotal trial's control arm).",
            "Overall survival: 22% of events observed at data cut; a log-logistic curve chosen by lowest AIC.",
            "Treatment effect: hazard ratio applied for a lifetime horizon (30 years).",
            "Subsequent treatments: costs from the trial, where 40% of control-arm patients crossed over to "
            "the new drug; no adjustment for crossover.",
            "Adverse events: grade ≥3 events costed for the first cycle only.",
            "Utilities: progression-based from the trial EQ-5D.",
            "Severity: the company applies a ×1.7 QALY weight.",
        ],
        "issues": [
            ("immature-os", "OS extrapolation chosen on statistical fit alone with very immature data", True, "High",
             "With 22% events, curve choice should rely on clinical plausibility and external data, not AIC alone."),
            ("crossover", "Crossover not adjusted for", True, "High",
             "Crossover dilutes the OS difference; adjustment methods (e.g. RPSFTM, IPCW) should be explored."),
            ("lifetime-effect", "Treatment effect assumed constant for 30 years", True, "Medium",
             "Ask for treatment-effect waning scenarios."),
            ("severity", "×1.7 severity weight claimed without showing the shortfall calculation", True, "Medium",
             "The weight depends on absolute and proportional QALY shortfall; it must be calculated, not asserted."),
            ("ae-first-cycle", "Adverse events costed only in the first cycle", True, "Low",
             "Usually minor, but check whether events recur over treatment duration."),
            ("comparator-docetaxel", "Docetaxel is an inappropriate comparator", False, None,
             "It is a standard second-line option and the trial control; not a planted flaw here."),
            ("utilities-progression", "Progression-based utilities are not acceptable", False, None,
             "Progression-based utilities are a common, accepted approach."),
        ],
    },
]


def score(scenario, flagged_ids):
    """Returns (points, max_points, found, missed, false_alarms) for the flagged issue ids."""
    flagged = set(flagged_ids)
    real = {i[0]: i for i in scenario["issues"] if i[2]}
    decoys = {i[0] for i in scenario["issues"] if not i[2]}
    found = [i for k, i in real.items() if k in flagged]
    missed = [i for k, i in real.items() if k not in flagged]
    false_alarms = [k for k in flagged if k in decoys]
    points = sum(POINTS[i[3]] for i in found) + DECOY_PENALTY * len(false_alarms)
    max_points = sum(POINTS[i[3]] for i in real.values())
    return points, max_points, found, missed, false_alarms
