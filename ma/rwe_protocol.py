"""Structured target-trial protocol and estimand builder.

The builder checks protocol coherence; it does not validate clinical choices or
replace a full protocol, SAP, or regulatory review.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class TrialProtocol:
    title: str = "Comparative effectiveness of treatment A versus active comparator"
    target_population: str = "Adults with the condition of interest who are eligible for either strategy"
    inclusion_criteria: str = "Document diagnosis, disease stage, and baseline eligibility window"
    exclusion_criteria: str = "Exclude prior outcome events when estimating first occurrence"
    treatment_strategy: str = "Initiate treatment A at baseline and follow the assigned strategy"
    comparator_strategy: str = "Initiate the active comparator at the same baseline"
    assignment_mechanism: str = "Observational treatment initiation"
    time_zero: str = "Eligibility, treatment assignment, and follow-up start are aligned"
    outcome: str = "First occurrence of the prespecified clinical outcome"
    follow_up_days: int = 365
    censoring_strategy: str = "Administrative end or loss of observable coverage"
    causal_contrast: str = "Treatment-policy (intention-to-treat analogue)"
    analysis_method: str = "AIPW standardised risk difference"
    confounding_strategy: str = "Propensity score plus outcome regression using prespecified baseline covariates"
    adherence_strategy: str = "Not applicable: treatment-policy contrast"
    competing_event_strategy: str = "No competing event expected for the selected endpoint"
    missing_data_strategy: str = "Describe missingness and perform prespecified sensitivity analysis"
    estimand_population: str = "All eligible new users at baseline"


@dataclass(frozen=True)
class ProtocolFinding:
    severity: str
    domain: str
    finding: str
    recommendation: str


@dataclass(frozen=True)
class ProtocolAssessment:
    score: int
    findings: tuple[ProtocolFinding, ...]
    estimand: str
    ready_for_review: bool


ASSIGNMENT_OPTIONS = (
    "Observational treatment initiation",
    "Hypothetical random assignment",
)
TIME_ZERO_OPTIONS = (
    "Eligibility, treatment assignment, and follow-up start are aligned",
    "Treatment assignment occurs after follow-up starts",
    "Eligibility and treatment assignment dates differ",
)
CONTRAST_OPTIONS = (
    "Treatment-policy (intention-to-treat analogue)",
    "Per-protocol",
    "As-treated",
)
ANALYSIS_OPTIONS = (
    "AIPW standardised risk difference",
    "IPTW weighted risk difference",
    "Kaplan–Meier / log-rank",
    "Cox proportional hazards",
    "Risk regression / standardisation",
    "Other / to be specified",
)
CONFOUNDING_OPTIONS = (
    "Propensity score plus outcome regression using prespecified baseline covariates",
    "Propensity-score weighting or matching",
    "Outcome regression with prespecified baseline covariates",
    "Design restriction / matching only",
    "None specified",
)
ADHERENCE_OPTIONS = (
    "Not applicable: treatment-policy contrast",
    "Censor at deviation with inverse-probability weights",
    "Clone–censor–weight approach",
    "Other prespecified per-protocol method",
    "Not specified",
)
COMPETING_OPTIONS = (
    "No competing event expected for the selected endpoint",
    "Treat competing events as competing risks and estimate cumulative incidence",
    "Use a cause-specific hazard estimand",
    "Competing events not yet addressed",
)
MISSING_OPTIONS = (
    "Describe missingness and perform prespecified sensitivity analysis",
    "Multiple imputation under a stated missing-at-random assumption",
    "Inverse-probability weighting for observation/censoring",
    "Complete-case analysis only",
    "Not specified",
)


def _finding(severity: str, domain: str, finding: str, recommendation: str) -> ProtocolFinding:
    return ProtocolFinding(severity, domain, finding, recommendation)


def assess_protocol(protocol: TrialProtocol) -> ProtocolAssessment:
    """Assess completeness and internal consistency of a target-trial protocol."""
    findings: list[ProtocolFinding] = []
    required = {
        "Target population": protocol.target_population,
        "Inclusion criteria": protocol.inclusion_criteria,
        "Exclusion criteria": protocol.exclusion_criteria,
        "Treatment strategy": protocol.treatment_strategy,
        "Comparator strategy": protocol.comparator_strategy,
        "Outcome": protocol.outcome,
        "Estimand population": protocol.estimand_population,
    }
    for domain, value in required.items():
        if not value.strip():
            findings.append(_finding("critical", domain, f"{domain} is blank.",
                                     f"Define {domain.lower()} before protocol review."))

    if protocol.follow_up_days <= 0 or protocol.follow_up_days > 3650:
        findings.append(_finding("critical", "Follow-up",
                                 "Follow-up must be between 1 and 3,650 days.",
                                 "Specify a clinically justified, finite follow-up horizon."))

    if protocol.time_zero != TIME_ZERO_OPTIONS[0]:
        findings.append(_finding(
            "critical", "Time zero",
            "Eligibility, treatment assignment, and follow-up are not aligned.",
            "Align eligibility assessment, strategy assignment, and start of outcome follow-up to avoid immortal-time and selection biases.",
        ))

    if protocol.assignment_mechanism == ASSIGNMENT_OPTIONS[0] and protocol.confounding_strategy == "None specified":
        findings.append(_finding(
            "critical", "Confounding control",
            "An observational comparison has no stated confounding-control strategy.",
            "Prespecify a causal diagram-informed set of baseline confounders and a defensible adjustment/design strategy.",
        ))
    elif protocol.assignment_mechanism == ASSIGNMENT_OPTIONS[1]:
        findings.append(_finding(
            "info", "Assignment",
            "Random assignment is a hypothetical target-trial feature, not something established by this observational dataset.",
            "State which randomised-trial assumptions cannot be emulated and how the observational analysis addresses measured confounding.",
        ))

    if protocol.causal_contrast == "Per-protocol" and protocol.adherence_strategy in (
        "Not applicable: treatment-policy contrast", "Not specified"
    ):
        findings.append(_finding(
            "critical", "Adherence",
            "A per-protocol contrast is selected without a method for handling deviations.",
            "Define adherence, grace periods, switching, discontinuation, and the per-protocol estimation method.",
        ))
    elif protocol.causal_contrast != "Per-protocol" and protocol.adherence_strategy != "Not applicable: treatment-policy contrast":
        findings.append(_finding(
            "warning", "Adherence",
            "The adherence method may not match the selected treatment-policy or as-treated contrast.",
            "Explain why this deviation-handling method is appropriate for the chosen causal contrast.",
        ))

    if protocol.competing_event_strategy == "Competing events not yet addressed":
        findings.append(_finding(
            "warning", "Competing events",
            "Competing events have not been addressed.",
            "Decide whether a competing-risk estimand is needed and distinguish cumulative incidence from cause-specific hazards.",
        ))
    if protocol.missing_data_strategy in ("Not specified", "Complete-case analysis only"):
        findings.append(_finding(
            "warning", "Missing data",
            "The missing-data plan is absent or limited to complete-case analysis.",
            "Describe missingness by variable and arm, assumptions, and sensitivity analyses; justify any complete-case approach.",
        ))
    if protocol.analysis_method == "Other / to be specified":
        findings.append(_finding(
            "warning", "Analysis",
            "The primary analysis method is not specified.",
            "Name the estimator, covariate set, variance method, diagnostics, and sensitivity analyses.",
        ))

    weights = {"critical": 0, "warning": 1, "info": 2}
    score = max(0, min(100, 100 - sum(30 if f.severity == "critical" else 12 if f.severity == "warning" else 3
                                      for f in findings)))
    estimand = (
        f"In {protocol.estimand_population or '[population to define]'}, compare "
        f"{protocol.treatment_strategy or '[treatment strategy]'} versus "
        f"{protocol.comparator_strategy or '[comparator strategy]'} over "
        f"{protocol.follow_up_days} days for {protocol.outcome or '[outcome to define]'}, "
        f"using a {protocol.causal_contrast.lower()} contrast and reporting "
        f"{protocol.analysis_method.lower()}."
    )
    critical = any(f.severity == "critical" for f in findings)
    return ProtocolAssessment(
        score=score,
        findings=tuple(findings),
        estimand=estimand,
        ready_for_review=not critical and bool(protocol.title.strip()),
    )


def protocol_to_dict(protocol: TrialProtocol) -> dict[str, Any]:
    """Return a JSON-serialisable protocol and its generated estimand/checks."""
    assessment = assess_protocol(protocol)
    return {
        "protocol": asdict(protocol),
        "estimand_statement": assessment.estimand,
        "assessment": {
            "score": assessment.score,
            "ready_for_review": assessment.ready_for_review,
            "findings": [asdict(item) for item in assessment.findings],
        },
        "limitations": [
            "Automated checks assess completeness and selected consistency rules only.",
            "They do not establish causal identification, clinical validity, or regulatory acceptability.",
            "A complete protocol and statistical analysis plan require expert review.",
        ],
    }
