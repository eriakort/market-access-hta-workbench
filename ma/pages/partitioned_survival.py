"""Interactive partitioned-survival cost-effectiveness model."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma.partitioned_survival import (
    CURVE_FAMILIES, ArmInputs, SurvivalCurve, fit_parametric_curve,
    run_partitioned_survival,
)
from ma.ui import page_header, section_title, tile_html


def _curve_editor(label, prefix, defaults):
    st.markdown(f"**{label}**")
    def default_at(index, fallback):
        return defaults[index] if len(defaults) > index else fallback
    family = st.selectbox(
        f"{label} distribution", CURVE_FAMILIES,
        index=CURVE_FAMILIES.index(defaults[0]), key=f"{prefix}_family",
    )
    if family == "exponential":
        rate = st.number_input("Annual hazard rate", min_value=0.001, max_value=5.0,
                               value=float(default_at(1, 0.1)), step=0.01, key=f"{prefix}_rate")
        params = {"rate": rate}
    elif family == "weibull":
        scale = st.number_input("Weibull scale (years)", min_value=0.05, max_value=100.0,
                                value=float(default_at(1, 5.0)), key=f"{prefix}_scale")
        shape = st.number_input("Weibull shape", min_value=0.05, max_value=10.0,
                                value=float(default_at(2, 1.0)), key=f"{prefix}_shape")
        params = {"scale": scale, "shape": shape}
    elif family == "gompertz":
        rate = st.number_input("Initial hazard rate", min_value=0.001, max_value=5.0,
                               value=float(defaults[1]), step=0.01, key=f"{prefix}_rate")
        trend = st.number_input("Hazard trend per year", min_value=-1.0, max_value=1.0,
                                value=float(default_at(2, 0.05)), step=0.01, key=f"{prefix}_trend")
        params = {"rate": rate, "trend": trend}
    else:
        mu = st.number_input("Log-time mean (mu)", min_value=-5.0, max_value=5.0,
                             value=float(default_at(1, 1.5)), step=0.1, key=f"{prefix}_mu")
        sigma = st.number_input("Log-time SD (sigma)", min_value=0.05, max_value=5.0,
                                value=float(default_at(2, 0.7)), step=0.05, key=f"{prefix}_sigma")
        params = {"mu": mu, "sigma": sigma}
    return SurvivalCurve(family, params)


def _arm_editor(name, prefix, os_defaults, pfs_defaults, tot_defaults, cost_defaults):
    st.subheader(name)
    left, right = st.columns(2)
    with left:
        os_curve = _curve_editor("Overall survival (OS)", f"{prefix}_os", os_defaults)
        pfs_curve = _curve_editor("Progression-free survival (PFS)", f"{prefix}_pfs", pfs_defaults)
        tot_curve = _curve_editor("Time to treatment discontinuation (ToT)", f"{prefix}_tot", tot_defaults)
    with right:
        st.markdown("**Costs and health-state utilities**")
        drug = st.number_input("Drug cost per month on treatment", 0.0, 1_000_000.0,
                               float(cost_defaults[0]), step=100.0, key=f"{prefix}_drug")
        admin = st.number_input("One-off administration cost", 0.0, 10_000_000.0,
                                float(cost_defaults[1]), step=100.0, key=f"{prefix}_admin")
        pfs_cost = st.number_input("PFS cost per month", 0.0, 1_000_000.0,
                                   float(cost_defaults[2]), step=50.0, key=f"{prefix}_pfs_cost")
        prog_cost = st.number_input("Progressed disease cost per month", 0.0, 1_000_000.0,
                                    float(cost_defaults[3]), step=50.0, key=f"{prefix}_prog_cost")
        pfs_utility = st.number_input("PFS utility", -1.0, 1.0, float(cost_defaults[4]),
                                      step=0.01, key=f"{prefix}_pfs_utility")
        prog_utility = st.number_input("Progressed disease utility", -1.0, 1.0,
                                       float(cost_defaults[5]), step=0.01,
                                       key=f"{prefix}_prog_utility")
    return ArmInputs(name, os_curve, pfs_curve, tot_curve, drug, admin, pfs_cost,
                     prog_cost, pfs_utility, prog_utility)


def render():
    page_header(
        "Analyse · Oncology partitioned survival",
        "Partitioned survival cost-effectiveness model",
        "Build PFS, progressed-disease and dead occupancy from OS and PFS curves. Model time on treatment separately.",
    )
    st.info(
        "Teaching model only. Use sourced Kaplan–Meier data, justify extrapolation, and validate against the "
        "HTA reference case before using outputs in a submission."
    )
    settings = st.columns(4)
    horizon = settings[0].number_input("Time horizon (years)", 1, 60, 20, key="psm_horizon")
    cycles = settings[1].selectbox("Cycles per year", [4, 12, 52], index=1, key="psm_cycles")
    disc_cost = settings[2].number_input("Cost discount rate", 0.0, 0.99, 0.035,
                                         step=0.005, format="%.3f", key="psm_disc_cost")
    disc_qaly = settings[3].number_input("QALY discount rate", 0.0, 0.99, 0.035,
                                         step=0.005, format="%.3f", key="psm_disc_qaly")
    threshold = st.number_input("Willingness-to-pay threshold per QALY", 0.0, 1_000_000.0,
                                30000.0, step=1000.0, key="psm_wtp")

    treatment_tab, comparator_tab = st.tabs(["Intervention", "Comparator"])
    with treatment_tab:
        treatment = _arm_editor(
            "Intervention", "psm_tx",
            ("weibull", 9.0, 1.2), ("weibull", 4.0, 1.1), ("exponential", 0.35),
            (4500, 1200, 350, 1800, 0.78, 0.58),
        )
    with comparator_tab:
        comparator = _arm_editor(
            "Comparator", "psm_ctrl",
            ("weibull", 8.0, 1.1), ("weibull", 3.5, 1.05), ("exponential", 0.45),
            (0, 0, 300, 1800, 0.76, 0.56),
        )

    try:
        result = run_partitioned_survival(
            treatment, comparator, horizon_years=int(horizon), cycles_per_year=int(cycles),
            discount_cost=disc_cost, discount_qaly=disc_qaly, threshold=threshold,
        )
    except ValueError as exc:
        st.error(f"Model inputs need attention: {exc}")
        return

    section_title(1, "Base-case results")
    tiles = st.columns(4)
    for col, label, value in [
        (tiles[0], "Incremental cost", f"{result.incremental_cost:,.0f}"),
        (tiles[1], "Incremental QALYs", f"{result.incremental_qaly:,.3f}"),
        (tiles[2], "ICER", "Dominated / no gain" if not np.isfinite(result.icer) else f"{result.icer:,.0f}"),
        (tiles[3], "Incremental NMB", f"{result.incremental_nmb:,.0f}"),
    ]:
        col.markdown(tile_html(label, value, "At entered threshold"), unsafe_allow_html=True)

    st.caption(
        f"Intervention: {result.treatment.qalys:.3f} QALYs, {result.treatment.life_years:.2f} life-years, "
        f"{result.treatment.total_cost:,.0f} cost. Comparator: {result.comparator.qalys:.3f} QALYs, "
        f"{result.comparator.life_years:.2f} life-years, {result.comparator.total_cost:,.0f} cost."
    )
    years = np.arange(result.cycles + 1, dtype=float) / cycles
    fig = go.Figure()
    for arm, dash in [
        (result.treatment, "solid"), (result.comparator, "dash")
    ]:
        fig.add_trace(go.Scatter(x=years, y=arm.os_curve, mode="lines",
                                 name=f"{arm.name} OS", line={"dash": dash}))
        fig.add_trace(go.Scatter(x=years, y=arm.pfs_curve, mode="lines",
                                 name=f"{arm.name} PFS", line={"dash": dash}))
    fig.update_layout(
        title="Extrapolated overall and progression-free survival",
        xaxis_title="Years from randomisation", yaxis_title="Survival probability",
        yaxis={"range": [0, 1]}, legend_title="Curve", height=430,
    )
    st.plotly_chart(fig, use_container_width=True)

    table = pd.DataFrame([
        {"Outcome": label, "Intervention": getattr(result.treatment, attr),
         "Comparator": getattr(result.comparator, attr)}
        for label, attr in [
            ("Life-years", "life_years"), ("QALYs", "qalys"),
            ("Progression-free years", "pfs_years"),
            ("Progressed-disease years", "progressed_years"),
            ("Time on treatment (years)", "time_on_treatment_years"),
            ("Total discounted cost", "total_cost"),
        ]
    ])
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.subheader("Model interpretation and review warnings")
    for warning in result.warnings:
        st.warning(warning)

    st.markdown("---")
    st.subheader("Calibrate a parametric curve to digitised KM coordinates")
    st.caption(
        "Paste comma-separated time and survival values (years, proportion), one pair per line. "
        "The coordinate fit is a teaching approximation, not an IPD likelihood fit."
    )
    with st.expander("Open KM coordinate calibration"):
        arm_name = st.selectbox("Curve to calibrate", ["Intervention OS", "Intervention PFS",
                                                       "Comparator OS", "Comparator PFS"])
        family = st.selectbox("Candidate parametric family", CURVE_FAMILIES, key="psm_fit_family")
        raw = st.text_area("KM coordinates: time_years,survival", value="1,0.95\n2,0.88\n3,0.78\n4,0.66",
                           key="psm_km_points")
        if st.button("Fit curve", key="psm_fit_button"):
            try:
                points = [line.split(",") for line in raw.splitlines() if line.strip()]
                times = [float(pair[0]) for pair in points]
                values = [float(pair[1]) for pair in points]
                fit = fit_parametric_curve(times, values, family)
                st.session_state["psm_last_fit"] = {
                    "curve": fit.curve, "rmse": fit.rmse, "warning": fit.calibration_warning,
                    "arm": arm_name,
                }
            except (ValueError, IndexError) as exc:
                st.error(f"Could not fit those points: {exc}")
        fitted = st.session_state.get("psm_last_fit")
        if fitted:
            st.write(f"Last fit: **{fitted['arm']}** · RMSE {fitted['rmse']:.4f}")
            st.json({"family": fitted["curve"].family, "parameters": fitted["curve"].parameters})
            st.caption(fitted["warning"])
            st.info("Copy the fitted family and parameters into the corresponding curve editor to use them in the current model.")
