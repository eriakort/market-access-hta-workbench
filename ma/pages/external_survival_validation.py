"""External validation page for locked parametric survival models."""
import numpy as np
import pandas as pd
import streamlit as st

from ma.external_survival_validation import validate_external_survival
from ma.ui import page_header, section_title


def render():
    page_header(
        "Analyse · External survival validation",
        "External validation and calibration",
        "Evaluate a prespecified survival model against an independent, right-censored validation cohort.",
    )
    st.warning(
        "Use an independent validation dataset. Do not fit or tune the model on these data and then "
        "describe the same-cohort results as external validation. Upload de-identified data only."
    )
    uploaded = st.file_uploader(
        "External validation IPD CSV (follow_up_years, event)",
        type=["csv"], key="external_survival_validation_csv",
    )
    if uploaded is None:
        st.info("Upload at least 10 independent patient records with follow-up time and event indicator.")
        return
    try:
        if uploaded.size > 2 * 1024 * 1024:
            raise ValueError("CSV exceeds the 2 MB upload limit.")
        frame = pd.read_csv(uploaded)
        if not {"follow_up_years", "event"}.issubset(frame.columns):
            raise ValueError("CSV must contain follow_up_years and event columns.")
        times = pd.to_numeric(frame["follow_up_years"], errors="raise").to_numpy()
        events = pd.to_numeric(frame["event"], errors="raise").to_numpy()
    except (ValueError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Could not read validation data: {exc}")
        return

    section_title(1, "Locked model specification")
    family = st.selectbox("Model family", ["weibull", "exponential"], key="external_val_family")
    if family == "weibull":
        c1, c2 = st.columns(2)
        scale = c1.number_input("Weibull scale (years)", min_value=0.001, value=5.0,
                                 step=0.1, key="external_val_scale")
        shape = c2.number_input("Weibull shape", min_value=0.001, value=1.2,
                                 step=0.05, key="external_val_shape")
        parameters = {"scale": scale, "shape": shape}
    else:
        rate = st.number_input("Exponential rate per year", min_value=0.001, value=0.15,
                               step=0.01, key="external_val_rate")
        parameters = {"rate": rate}
    default_max = max(0.2, float(np.nanmax(times))) if len(times) else 5.0
    upper = float(np.nanmax(times))
    default_points = [round(upper * fraction, 2) for fraction in (0.25, 0.5, 0.75)]
    default_points = sorted(set(v for v in default_points if v > 0))
    st.caption("Enter at least two evaluation times, in years, within observed external follow-up.")
    raw_times = st.text_input(
        "Evaluation times (comma-separated years)",
        value=", ".join(str(v) for v in default_points),
        key="external_val_times",
    )
    if st.button("Run external validation", type="primary", key="run_external_survival_validation"):
        try:
            horizons = [float(value.strip()) for value in raw_times.split(",") if value.strip()]
            result = validate_external_survival(
                times, events, family=family, parameters=parameters,
                evaluation_times=horizons,
            )
            st.session_state["external_survival_validation_result"] = {
                "calibration": list(result.calibration),
                "brier_scores": list(result.brier_scores),
                "integrated_brier_score": result.integrated_brier_score,
                "n": result.n, "events": result.events, "censoring": result.censoring,
                "warnings": list(result.warnings),
            }
        except (ValueError, TypeError) as exc:
            st.error(f"Validation could not run: {exc}")
    saved = st.session_state.get("external_survival_validation_result")
    if saved:
        section_title(2, "External validation results")
        metrics = st.columns(4)
        metrics[0].metric("Validation patients", f"{saved['n']:,}")
        metrics[1].metric("Observed events", f"{saved['events']:,}")
        metrics[2].metric("Censored", f"{saved['censoring']:,}")
        ibs = saved["integrated_brier_score"]
        metrics[3].metric("Integrated Brier score", "Not estimable" if not np.isfinite(ibs) else f"{ibs:.4f}")
        st.subheader("Calibration against external Kaplan–Meier")
        st.dataframe(pd.DataFrame(saved["calibration"]), hide_index=True, use_container_width=True)
        if saved["brier_scores"]:
            st.subheader("Censoring-adjusted prediction error")
            st.dataframe(pd.DataFrame(saved["brier_scores"]), hide_index=True, use_container_width=True)
        for warning in saved["warnings"]:
            st.warning(warning)
        st.caption(
            "IPCW scores are conditional on independent censoring and adequate censoring support. "
            "Greenwood standard errors quantify sampling uncertainty in the external KM estimate."
        )
