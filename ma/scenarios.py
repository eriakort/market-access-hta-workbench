"""Scenario management and reconciliation for deterministic CEM analyses.

The module is deliberately independent of Streamlit. Scenario inputs are
snapshots, not references to mutable UI state; comparison results are generated
from the same model engine and retain the threshold and assumptions used.
"""
from __future__ import annotations

import math
from typing import Mapping, Sequence

from ma import cem


def validate_parameters(params: Mapping[str, object]) -> list[str]:
    """Return actionable model-input and accounting validation findings."""
    findings: list[str] = []
    required = set(cem.DEFAULTS)
    missing = sorted(required - set(params))
    if missing:
        findings.append("Missing model inputs: " + ", ".join(missing))
        return findings

    numeric = (
        "p_prog", "p_die_pf", "p_die_prog", "hr", "hr_lo", "hr_hi",
        "c_drug", "c_comp", "c_pf", "c_prog", "u_pf", "u_prog",
        "dr_cost", "dr_qaly", "horizon",
    )
    values: dict[str, float] = {}
    for key in numeric:
        try:
            value = float(params[key])
        except (TypeError, ValueError):
            findings.append(f"{key} must be numeric.")
            continue
        if not math.isfinite(value):
            findings.append(f"{key} must be finite.")
        else:
            values[key] = value

    for key in ("p_prog", "p_die_pf", "p_die_prog"):
        if key in values and not 0 <= values[key] <= 1:
            findings.append(f"{key} must be between 0 and 1.")
    if all(k in values for k in ("p_prog", "p_die_pf")):
        if values["p_prog"] + values["p_die_pf"] > 1 + 1e-12:
            findings.append("Comparator progression plus progression-free death probabilities exceed 1.")
    if all(k in values for k in ("hr", "hr_lo", "hr_hi")):
        if not 0 < values["hr_lo"] < values["hr"] < values["hr_hi"]:
            findings.append("Hazard-ratio confidence interval must satisfy 0 < lower < estimate < upper.")
    for key in ("c_drug", "c_comp", "c_pf", "c_prog"):
        if key in values and values[key] < 0:
            findings.append(f"{key} cannot be negative.")
    for key in ("u_pf", "u_prog"):
        if key in values and not 0 <= values[key] <= 1:
            findings.append(f"{key} must be between 0 and 1.")
    for key in ("dr_cost", "dr_qaly"):
        if key in values and not 0 <= values[key] < 1:
            findings.append(f"{key} must be between 0 and 1.")
    if "horizon" in values and (values["horizon"] < 1 or not values["horizon"].is_integer()):
        findings.append("horizon must be a whole number of at least one year.")
    if params.get("waning") == "Fades linearly":
        try:
            start, end = int(params["wane_start"]), int(params["wane_end"])
            if not 0 <= start < end <= int(values.get("horizon", 0)):
                findings.append("Linear waning requires 0 <= fade start < fade end <= horizon.")
        except (KeyError, TypeError, ValueError):
            findings.append("Linear waning requires valid start and end years.")
    try:
        max_tx = int(params.get("max_tx_years", 0))
        if max_tx < 0 or max_tx > int(values.get("horizon", 0)):
            findings.append("Maximum treatment duration must be between 0 and the model horizon.")
    except (TypeError, ValueError):
        findings.append("Maximum treatment duration must be a whole number.")
    return findings


def run_scenario(name: str, params: Mapping[str, object], threshold: float) -> dict:
    """Run one validated scenario and return a reproducible result record."""
    label = str(name).strip()
    if not label:
        raise ValueError("scenario name cannot be blank")
    issues = validate_parameters(params)
    if issues:
        raise ValueError("; ".join(issues))
    if not math.isfinite(float(threshold)) or float(threshold) < 0:
        raise ValueError("willingness-to-pay threshold must be a finite non-negative value")
    result = cem.run(dict(params))
    inc_cost, inc_qaly = float(result["inc_cost"]), float(result["inc_qaly"])
    nmb = inc_qaly * float(threshold) - inc_cost
    icer = cem.describe_icer(inc_cost, inc_qaly)
    if inc_cost < 0 and inc_qaly > 0:
        quadrant = "Dominant"
    elif inc_cost > 0 and inc_qaly < 0:
        quadrant = "Dominated"
    elif inc_qaly > 0:
        quadrant = "More effective, more costly" if inc_cost > 0 else "More effective, less costly"
    elif inc_qaly < 0:
        quadrant = "Less effective, more costly" if inc_cost > 0 else "Less effective, less costly"
    else:
        quadrant = "No incremental health gain"
    return {
        "name": label,
        "threshold": float(threshold),
        "inc_cost": inc_cost,
        "inc_qaly": inc_qaly,
        "icer": icer,
        "nmb": nmb,
        "quadrant": quadrant,
        "cost_effective": bool(nmb >= 0 and inc_qaly > 0),
        "comp_cost": float(result["comp_cost"]),
        "trt_cost": float(result["trt_cost"]),
        "comp_qaly": float(result["comp_qaly"]),
        "trt_qaly": float(result["trt_qaly"]),
        "inc_cost_reconciles": math.isclose(
            inc_cost, float(result["trt_cost"]) - float(result["comp_cost"]),
            rel_tol=1e-9, abs_tol=1e-7,
        ),
        "inc_qaly_reconciles": math.isclose(
            inc_qaly, float(result["trt_qaly"]) - float(result["comp_qaly"]),
            rel_tol=1e-9, abs_tol=1e-9,
        ),
        "nmb_reconciles": math.isclose(nmb, inc_qaly * float(threshold) - inc_cost,
                                       rel_tol=1e-9, abs_tol=1e-7),
    }


def compare_scenarios(scenarios: Sequence[Mapping[str, object]]) -> list[dict]:
    """Run named scenario snapshots and return results in supplied order."""
    names = [str(s.get("name", "")).strip().casefold() for s in scenarios]
    if len(names) != len(set(names)):
        raise ValueError("scenario names must be unique (case-insensitive)")
    if not scenarios:
        return []
    output = []
    for scenario in scenarios:
        output.append(run_scenario(
            str(scenario.get("name", "")),
            scenario["params"],
            float(scenario["threshold"]),
        ))
    return output
