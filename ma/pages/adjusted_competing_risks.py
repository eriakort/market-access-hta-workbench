"""Upload-driven covariate-adjusted competing-risks regression."""
import numpy as np
import pandas as pd
import streamlit as st

from ma.adjusted_competing_risks import fit_adjusted_fine_gray
from ma.ui import page_header, section_title


def render():
    page_header(
        "Analyse · Competing risks",
        "Covariate-adjusted competing-risks regression",
        "Fit a Fine–Gray subdistribution-hazard model to de-identified patient-level data and estimate standardized absolute risks.",
    )
    st.warning(
        "Educational implementation, not a validated clinical analysis package. "
        "Use de-identified data only. Model-based adjustment does not establish causality."
    )
    upload = st.file_uploader(
        "CSV: follow_up_years, event_type, treatment and numeric baseline covariates",
        type=["csv"], key="adjusted_cr_upload",
    )
    if upload is None:
        st.info("Required: follow_up_years; event_type (0=censor, 1=event of interest, 2=competing event); and a binary treatment column.")
        return
    try:
        if upload.size > 2 * 1024 * 1024:
            raise ValueError("CSV exceeds the 2 MB upload limit.")
        frame = pd.read_csv(upload)
        required = {"follow_up_years", "event_type"}
        if not required.issubset(frame.columns):
            raise ValueError("CSV must contain follow_up_years and event_type.")
        if len(frame) > 100000:
            raise ValueError("CSV exceeds the 100,000-row limit.")
        numeric = frame.apply(pd.to_numeric, errors="coerce")
        if numeric[["follow_up_years", "event_type"]].isna().any().any():
            raise ValueError("Follow-up and event codes must be numeric and complete.")
        candidates = [c for c in frame.columns if c not in required]
        if not candidates:
            raise ValueError("Add a binary treatment column and at least one baseline covariate.")
        treatment = st.selectbox("Binary treatment column (0/1)", candidates, key="adjusted_cr_treatment")
        covariates = st.multiselect(
            "Numeric baseline adjustment covariates",
            [c for c in candidates if c != treatment],
            default=[c for c in candidates if c != treatment][:3],
            key="adjusted_cr_covariates",
        )
        if not covariates:
            st.info("Select at least one pre-specified baseline covariate.")
            return
        selected = [treatment] + covariates
        values = frame[selected].apply(pd.to_numeric, errors="coerce")
        if values.isna().any().any():
            raise ValueError("Treatment and selected covariates must be numeric and complete; encode categories as numeric indicators.")
        treatment_values = set(values[treatment].unique())
        if treatment_values != {0, 1}:
            raise ValueError("Treatment must be coded exactly 0 and 1.")
        max_follow = float(numeric["follow_up_years"].max())
        horizon = st.number_input("Prediction horizon (same unit as follow_up_years)", min_value=0.01,
                                  max_value=max_follow, value=min(365.0, max_follow), step=1.0,
                                  key="adjusted_cr_horizon")
        if st.button("Fit adjusted Fine–Gray model", type="primary", key="run_adjusted_cr"):
            result = fit_adjusted_fine_gray(
                numeric["follow_up_years"].to_numpy(),
                numeric["event_type"].to_numpy(),
                values.to_numpy(dtype=float),
                selected,
                treatment_column=0,
                horizon=float(horizon),
            )
            st.session_state["adjusted_cr_result"] = {
                "n": result.n, "events": result.events, "competing": result.competing_events,
                "censored": result.censored, "coefficients": list(result.coefficients),
                "sahr": result.treatment_sahr, "ci": list(result.treatment_ci),
                "treated": result.standardized_treatment_risk,
                "comparator": result.standardized_comparator_risk,
                "rd": result.standardized_risk_difference, "horizon": result.horizon,
                "warnings": list(result.warnings),
            }
    except (ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Model could not be fitted: {exc}")
        return
    saved = st.session_state.get("adjusted_cr_result")
    if not saved:
        return
    section_title(1, "Cohort and event support")
    a, b, c, d = st.columns(4)
    a.metric("Patients", f"{saved['n']:,}")
    b.metric("Events of interest", f"{saved['events']:,}")
    c.metric("Competing events", f"{saved['competing']:,}")
    d.metric("Censored", f"{saved['censored']:,}")
    section_title(2, "Adjusted association")
    st.metric("Treatment subdistribution HR", f"{saved['sahr']:.3f}",
              delta=f"95% Wald CI {saved['ci'][0]:.3f}–{saved['ci'][1]:.3f}", delta_color="off")
    st.dataframe(pd.DataFrame(saved["coefficients"]), hide_index=True, use_container_width=True)
    section_title(3, "Standardized absolute cumulative incidence")
    left, right, diff = st.columns(3)
    left.metric("Treatment risk", f"{saved['treated']:.1%}")
    right.metric("Comparator risk", f"{saved['comparator']:.1%}")
    diff.metric("Risk difference", f"{saved['rd']:+.1%}")
    st.caption(f"Model-based standardized risks at {saved['horizon']:g} follow-up units, averaged over the observed covariate distribution.")
    for warning in saved["warnings"]:
        st.warning(warning)
