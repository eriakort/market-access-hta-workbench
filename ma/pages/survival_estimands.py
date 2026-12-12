"""Interactive restricted-mean survival time and extrapolation diagnostics."""
import numpy as np
import pandas as pd
import streamlit as st

from ma.survival_estimands import compare_survival_estimands
from ma.ui import page_header, section_title


def _curve_inputs(label: str, key: str):
    st.markdown(f"**{label}**")
    family = st.selectbox("Curve family", ["weibull", "exponential", "gompertz", "lognormal", "mixture_cure_weibull"], key=f"{key}_family")
    if family == "mixture_cure_weibull":
        a, b, c = st.columns(3)
        return family, {
            "scale": a.number_input("Susceptible Weibull scale (years)", min_value=0.01, value=5.0, key=f"{key}_scale"),
            "shape": b.number_input("Susceptible Weibull shape", min_value=0.01, value=1.2, key=f"{key}_shape"),
            "cure_fraction": c.number_input("Long-term event-free fraction", min_value=0.0, max_value=0.95, value=0.20, key=f"{key}_cure"),
        }
    if family == "weibull":
        a, b = st.columns(2)
        return family, {"scale": a.number_input("Scale (years)", min_value=0.01, value=5.0, key=f"{key}_scale"),
                        "shape": b.number_input("Shape", min_value=0.01, value=1.2, key=f"{key}_shape")}
    if family == "exponential":
        return family, {"rate": st.number_input("Rate per year", min_value=0.001, value=0.15, key=f"{key}_rate")}
    if family == "gompertz":
        a, b = st.columns(2)
        return family, {"rate": a.number_input("Initial rate", min_value=0.001, value=0.12, key=f"{key}_rate"),
                        "trend": b.number_input("Hazard trend", value=0.03, step=0.01, key=f"{key}_trend")}
    a, b = st.columns(2)
    return family, {"mu": a.number_input("Log-time mean", value=1.0, step=0.1, key=f"{key}_mu"),
                    "sigma": b.number_input("Log-time SD", min_value=0.01, value=0.6, key=f"{key}_sigma")}


def render():
    page_header(
        "Analyse · Survival estimands",
        "Restricted mean survival & extrapolation diagnostics",
        "Compare median and landmark survival with restricted mean survival time (RMST) at a prespecified horizon.",
    )
    st.warning(
        "This is a curve-based analysis of entered parametric assumptions. The observed follow-up window "
        "does not turn model-based RMST into an empirical Kaplan–Meier estimate."
    )
    section_title(1, "Analysis settings")
    left, right = st.columns(2)
    observed = left.number_input("Observed follow-up window (years)", min_value=0.1, value=3.0, step=0.5)
    horizon = right.number_input("RMST truncation / extrapolation horizon (years)", min_value=0.1, value=10.0, step=1.0)
    landmarks = st.text_input("Landmark times (comma-separated years)", value="1, 2, 3, 5")
    section_title(2, "Locked survival curves")
    c1, c2 = st.columns(2)
    with c1:
        tf, tp = _curve_inputs("Intervention", "rmst_t")
    with c2:
        cf, cp = _curve_inputs("Comparator", "rmst_c")
    if st.button("Calculate survival estimands", type="primary"):
        try:
            lm = [float(x.strip()) for x in landmarks.split(",") if x.strip()]
            result = compare_survival_estimands(
                tf, tp, cf, cp, observed_followup_years=observed,
                horizon_years=horizon, landmark_times=lm,
            )
            st.session_state["survival_estimands_result"] = {
                "treatment": result.treatment.__dict__,
                "comparator": result.comparator.__dict__,
                "incremental_rmst_observed_window": result.incremental_rmst_observed_window,
                "incremental_rmst_full_horizon": result.incremental_rmst_full_horizon,
                "horizon_years": result.horizon_years,
                "warnings": list(result.warnings),
            }
        except (ValueError, TypeError, KeyError) as exc:
            st.error(f"Could not calculate estimands: {exc}")
    saved = st.session_state.get("survival_estimands_result")
    if saved:
        section_title(3, "Comparative results")
        metrics = st.columns(2)
        metrics[0].metric("Incremental RMST · observed window", f"{saved['incremental_rmst_observed_window']:.3f} years")
        metrics[1].metric(f"Incremental RMST · {saved['horizon_years']:g}-year horizon",
                          f"{saved['incremental_rmst_full_horizon']:.3f} years")
        rows = []
        for label, key in [("Intervention", "treatment"), ("Comparator", "comparator")]:
            item = saved[key]
            rows.append({
                "Arm": label,
                "Median survival (years)": item["median_survival"] if item["median_survival"] is not None else "Not reached",
                "RMST · observed window": item["rmst_observed_window"],
                "RMST · full horizon": item["rmst_full_horizon"],
                "Extrapolated RMST": item["extrapolated_rmst"],
                "Extrapolated share": item["extrapolated_rmst_share"],
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.subheader("Landmark survival")
        landmark_rows = []
        for label, key in [("Intervention", "treatment"), ("Comparator", "comparator")]:
            for point in saved[key]["landmark_survival"]:
                landmark_rows.append({"Arm": label, **point})
        st.dataframe(pd.DataFrame(landmark_rows), hide_index=True, use_container_width=True)
        for warning in saved["warnings"]:
            st.warning(warning)
