"""Canonical HEOR Academy curriculum and progress-key helpers."""
from __future__ import annotations

GRADUATE_TRACK = {
    "key": "graduate",
    "title": "Graduate pathway — HEOR modelling foundations",
    "description": "Build defensible decision models from the decision problem through uncertainty and communication.",
    "stages": [
        {"id": "G01", "title": "HEOR foundations and decision problems", "primary": "HEOR", "secondary": ["HTA"], "outcome": "Specify population, intervention, comparator, perspective, horizon and decision context."},
        {"id": "G02", "title": "Clinical evidence and model conceptualisation", "primary": "HEOR", "secondary": ["Clinical evidence"], "outcome": "Translate PICO, pathways and evidence into a defensible model structure."},
        {"id": "G03", "title": "Decision trees and diagnostic pathways", "primary": "HEOR", "secondary": ["Clinical"], "outcome": "Calculate true/false positive and negative branches and expected outcomes."},
        {"id": "G04", "title": "Cohort Markov modelling", "primary": "HEOR", "secondary": ["Model validation"], "outcome": "Build and validate a multi-state cohort model with cycle rewards."},
        {"id": "G05", "title": "Costs, utilities and QALYs", "primary": "HEOR", "secondary": ["Evidence appraisal"], "outcome": "Define resource use, valuation, utility and QALY calculations."},
        {"id": "G06", "title": "Discounting, half-cycle correction and model QA", "primary": "HEOR", "secondary": ["Methods"], "outcome": "Apply timing conventions and document structural and numerical checks."},
        {"id": "G07", "title": "Deterministic and scenario analysis", "primary": "HEOR", "secondary": ["Uncertainty"], "outcome": "Identify influential assumptions and design credible scenarios."},
        {"id": "G08", "title": "Probabilistic sensitivity analysis and CEAC", "primary": "HEOR", "secondary": ["Uncertainty"], "outcome": "Sample model parameters and interpret cost-effectiveness using incremental NMB."},
        {"id": "G09", "title": "Survival analysis and extrapolation", "primary": "HEOR", "secondary": ["Clinical evidence"], "outcome": "Assess parametric survival fit, plausibility and extrapolation uncertainty."},
        {"id": "G10", "title": "Integrated evaluation and model defence", "primary": "HEOR", "secondary": ["HTA"], "outcome": "Present an auditable evaluation and defend assumptions to a reviewer."},
    ],
}
PROFESSIONAL_TRACK = {
    "key": "professional",
    "title": "Entry-level professional pathway — applied HEOR",
    "description": "Develop the technical and review skills expected in day-to-day HEOR analyst work.",
    "stages": [
        {"id": "P01", "title": "Model conceptualisation and protocol", "primary": "HEOR", "secondary": ["HTA"], "outcome": "Create a model protocol, conceptual model and analysis plan."},
        {"id": "P02", "title": "Advanced Markov structures and validation", "primary": "HEOR", "secondary": ["Model review"], "outcome": "Validate state transitions, cohort trace, rewards and edge cases."},
        {"id": "P03", "title": "Survival extrapolation and partitioned survival", "primary": "HEOR", "secondary": ["Oncology"], "outcome": "Compare parametric extrapolations and partitioned-survival assumptions."},
        {"id": "P04", "title": "Advanced PSA and value of information", "primary": "HEOR", "secondary": ["Uncertainty"], "outcome": "Run parameter-level PSA, CEAC and introductory value-of-information analysis."},
        {"id": "P05", "title": "Evidence synthesis for economic models", "primary": "HEOR", "secondary": ["Evidence synthesis"], "outcome": "Translate comparative clinical evidence into model parameters."},
        {"id": "P06", "title": "Calibration, validation and independent review", "primary": "HEOR", "secondary": ["Quality assurance"], "outcome": "Produce a reproducible QA log and independent model review."},
        {"id": "P07", "title": "R and Python reproducible modelling", "primary": "HEOR", "secondary": ["Programming"], "outcome": "Create version-controlled, reproducible model code and outputs."},
        {"id": "P08", "title": "Budget impact and affordability", "primary": "Market Access", "secondary": ["HEOR"], "outcome": "Build population-based budget impact scenarios and affordability interpretation."},
        {"id": "P09", "title": "Equity and distributional CEA", "primary": "HEOR", "secondary": ["Specialist elective"], "outcome": "Disaggregate costs and outcomes and explain equity trade-offs."},
        {"id": "P10", "title": "AI-assisted modelling and human validation", "primary": "HEOR", "secondary": ["Specialist elective"], "outcome": "Validate generated code against known results and document limitations."},
    ],
}
TRACKS = {"graduate": GRADUATE_TRACK, "professional": PROFESSIONAL_TRACK}


def stage_key(track_key: str, stage_id: str) -> str:
    if track_key not in TRACKS or stage_id not in {s["id"] for s in TRACKS[track_key]["stages"]}:
        raise ValueError("Unknown curriculum track or stage identifier.")
    return f"{track_key}:{stage_id}"


def stages_for_category(track_key: str, category: str = "All") -> list[dict]:
    stages = TRACKS[track_key]["stages"]
    if category == "All":
        return list(stages)
    return [s for s in stages if s["primary"] == category or category in s["secondary"]]
