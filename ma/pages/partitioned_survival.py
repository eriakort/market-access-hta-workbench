"""Interactive partitioned-survival cost-effectiveness model."""
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma.partitioned_survival import (
    CURVE_FAMILIES, ArmInputs, SurvivalCurve, fit_parametric_curve,
    run_partitioned_survival, run_partitioned_survival_psa,
)
from ma.pages.model_workspace_ui import apply_pending_workspace, collect_workspace_inputs, render_workspace_manager
from ma.ui import page_header, section_title, tile_html


def _curve_editor(label, prefix, defaults):
    st.markdown(f"**{label}**")
    def default_at(index, fallback):
        return defaults[index] if len(defaults) > index else fallback
    family = st.selectbox(
        f"{label} distribution", CURVE_FAMILIES + ("mixture_cure_weibull",),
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
    elif family == "mixture_cure_weibull":
        scale = st.number_input("Susceptible Weibull scale (years)", min_value=0.05, max_value=100.0,
                                value=float(default_at(1, 5.0)), key=f"{prefix}_scale")
        shape = st.number_input("Susceptible Weibull shape", min_value=0.05, max_value=10.0,
                                value=float(default_at(2, 1.0)), key=f"{prefix}_shape")
        cure = st.number_input("Long-term event-free fraction (mixture cure)", min_value=0.0, max_value=0.95,
                               value=0.20, step=0.01, key=f"{prefix}_cure_fraction")
        params = {"scale": scale, "shape": shape, "cure_fraction": cure}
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
        st.markdown("**Post-progression treatment and adverse events**")
        switch_probability = st.slider("Share of progressed patients receiving subsequent therapy",
                                        0.0, 1.0, 0.0, 0.05, key=f"{prefix}_switch_probability")
        subsequent_cost = st.number_input("Subsequent therapy cost per month on therapy",
                                          0.0, 1_000_000.0, 0.0, step=100.0,
                                          key=f"{prefix}_subsequent_cost")
        ae_rate = st.number_input("Adverse events per treatment-year", 0.0, 100.0, 0.0,
                                  step=0.1, key=f"{prefix}_ae_rate")
        ae_cost = st.number_input("Cost per adverse event", 0.0, 10_000_000.0, 0.0,
                                  step=50.0, key=f"{prefix}_ae_cost")
        ae_disutility = st.number_input("QALY loss per adverse event", 0.0, 2.0, 0.0,
                                        step=0.01, key=f"{prefix}_ae_disutility")
    return ArmInputs(name, os_curve, pfs_curve, tot_curve, drug, admin, pfs_cost,
                     prog_cost, pfs_utility, prog_utility, switch_probability,
                     subsequent_cost, ae_rate, ae_cost, ae_disutility)


def render():
    apply_pending_workspace("psm")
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
            ("Subsequent therapy years", "subsequent_therapy_years"),
            ("Expected adverse events", "expected_adverse_events"),
            ("Total discounted cost", "total_cost"),
        ]
    ])
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.subheader("Model interpretation and review warnings")
    for warning in result.warnings:
        st.warning(warning)


    workspace_keys = [
        "psm_horizon", "psm_cycles", "psm_disc_cost", "psm_disc_qaly", "psm_wtp",
        "psm_tx_os_family", "psm_tx_os_rate", "psm_tx_os_scale", "psm_tx_os_shape", "psm_tx_os_trend", "psm_tx_os_mu", "psm_tx_os_sigma", "psm_tx_os_cure_fraction",
        "psm_tx_pfs_family", "psm_tx_pfs_rate", "psm_tx_pfs_scale", "psm_tx_pfs_shape", "psm_tx_pfs_trend", "psm_tx_pfs_mu", "psm_tx_pfs_sigma", "psm_tx_pfs_cure_fraction",
        "psm_tx_tot_family", "psm_tx_tot_rate", "psm_tx_tot_scale", "psm_tx_tot_shape", "psm_tx_tot_trend", "psm_tx_tot_mu", "psm_tx_tot_sigma", "psm_tx_tot_cure_fraction",
        "psm_tx_drug", "psm_tx_admin", "psm_tx_pfs_cost", "psm_tx_prog_cost", "psm_tx_pfs_utility", "psm_tx_prog_utility",
        "psm_tx_switch_probability", "psm_tx_subsequent_cost", "psm_tx_ae_rate", "psm_tx_ae_cost", "psm_tx_ae_disutility",
        "psm_ctrl_os_family", "psm_ctrl_os_rate", "psm_ctrl_os_scale", "psm_ctrl_os_shape", "psm_ctrl_os_trend", "psm_ctrl_os_mu", "psm_ctrl_os_sigma", "psm_ctrl_os_cure_fraction",
        "psm_ctrl_pfs_family", "psm_ctrl_pfs_rate", "psm_ctrl_pfs_scale", "psm_ctrl_pfs_shape", "psm_ctrl_pfs_trend", "psm_ctrl_pfs_mu", "psm_ctrl_pfs_sigma", "psm_ctrl_pfs_cure_fraction",
        "psm_ctrl_tot_family", "psm_ctrl_tot_rate", "psm_ctrl_tot_scale", "psm_ctrl_tot_shape", "psm_ctrl_tot_trend", "psm_ctrl_tot_mu", "psm_ctrl_tot_sigma", "psm_ctrl_tot_cure_fraction",
        "psm_ctrl_drug", "psm_ctrl_admin", "psm_ctrl_pfs_cost", "psm_ctrl_prog_cost", "psm_ctrl_pfs_utility", "psm_ctrl_prog_utility",
        "psm_ctrl_switch_probability", "psm_ctrl_subsequent_cost", "psm_ctrl_ae_rate", "psm_ctrl_ae_cost", "psm_ctrl_ae_disutility",
        "psm_psa_cv", "psm_psa_n", "psm_psa_seed",
    ]
    section_title(2, "Probabilistic sensitivity analysis",
                 "Propagate parametric survival-curve coefficient uncertainty through the economic model.")
    st.caption(
        "This PSA varies curve coefficients only. Costs, utilities, curve-family choice and model structure "
        "remain fixed. The default CV is a teaching assumption, not an evidence-derived standard error or "
        "joint covariance estimate. Replace it with sourced parameter uncertainty before decision use."
    )
    psa_cols = st.columns(3)
    parameter_cv = psa_cols[0].slider("Curve-parameter CV (%)", 0, 75, 10, 5, key="psm_psa_cv") / 100
    simulations = psa_cols[1].select_slider("PSA draws", [100, 250, 500, 1000, 2000], value=500, key="psm_psa_n")
    seed = psa_cols[2].number_input("PSA seed", 0, 99_999, 2026, step=1, key="psm_psa_seed")
    render_workspace_manager(
        "partitioned_survival", collect_workspace_inputs(workspace_keys), "psm",
        title="Saved partitioned-survival workspaces",
    )

    if st.button("Run partitioned-survival PSA", key="psm_run_psa"):
        try:
            psa = run_partitioned_survival_psa(
                treatment, comparator, horizon_years=int(horizon), cycles_per_year=int(cycles),
                discount_cost=disc_cost, discount_qaly=disc_qaly, threshold=threshold,
                parameter_cv=parameter_cv, simulations=int(simulations), seed=int(seed),
            )
            st.session_state["psm_psa_result"] = {
                "incremental_cost": psa.incremental_cost.tolist(),
                "incremental_qaly": psa.incremental_qaly.tolist(),
                "incremental_nmb": psa.incremental_nmb.tolist(),
                "requested_draws": psa.requested_draws, "rejected_draws": psa.rejected_draws,
                "seed": psa.seed, "probability": psa.probability_cost_effective(),
                "summary": psa.summary(),
            }
        except ValueError as exc:
            st.error(f"PSA could not complete: {exc}")
    saved_psa = st.session_state.get("psm_psa_result")
    if saved_psa:
        p = saved_psa["probability"]
        psa_tiles = st.columns(3)
        psa_tiles[0].markdown(tile_html("Probability cost-effective", f"{p:.1%}",
            f"at {threshold:,.0f} per QALY",
            tone="positive" if p >= 0.7 else ("caution" if p >= 0.4 else "negative")), unsafe_allow_html=True)
        cost_ci = saved_psa["summary"]["incremental_cost_95"]
        qaly_ci = saved_psa["summary"]["incremental_qaly_95"]
        psa_tiles[1].markdown(tile_html("95% interval · incremental cost", f"{cost_ci[0]:,.0f} to {cost_ci[1]:,.0f}"), unsafe_allow_html=True)
        psa_tiles[2].markdown(tile_html("95% interval · incremental QALYs", f"{qaly_ci[0]:.3f} to {qaly_ci[1]:.3f}"), unsafe_allow_html=True)
        st.caption(
            f"{saved_psa['requested_draws']:,} accepted draws · seed {saved_psa['seed']} · "
            f"{saved_psa['rejected_draws']:,} invalid draws rejected because sampled PFS exceeded OS."
        )
        cloud = go.Figure(go.Scatter(x=saved_psa["incremental_qaly"], y=saved_psa["incremental_cost"],
                                     mode="markers", marker={"size": 5, "opacity": 0.45}, name="PSA draws"))
        cloud.add_hline(y=0, line_dash="dot")
        cloud.add_vline(x=0, line_dash="dot")
        cloud.update_layout(title="Partitioned-survival probabilistic cost-effectiveness plane",
                            xaxis_title="Incremental QALYs", yaxis_title="Incremental cost", height=420)
        st.plotly_chart(cloud, use_container_width=True)
        st.caption(
            "Intervals describe the simulated parameter distribution under the entered teaching assumptions; "
            "they are not frequentist confidence intervals. No model-family or structural uncertainty is included."
        )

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


    st.markdown("---")
    section_title(3, "Censored-IPD survival fitting and validation",
                  "Fit exponential and Weibull likelihoods using event and censoring indicators.")
    st.caption(
        "Upload a de-identified CSV with follow_up_years and event (1=event, 0=censored). "
        "Optional entry_years supports delayed entry. Do not upload identifiable patient data."
    )
    from ma.survival_validation import compare_ipd_survival_models, sample_fitted_parameters
    uploaded = st.file_uploader("De-identified individual patient survival data (CSV)",
                                type=["csv"], key="psm_ipd_upload")
    if uploaded is not None:
        try:
            if uploaded.size > 2_000_000:
                raise ValueError("CSV must be no larger than 2 MB.")
            ipd = pd.read_csv(uploaded)
            required = {"follow_up_years", "event"}
            if not required.issubset(ipd.columns):
                raise ValueError("CSV must contain follow_up_years and event columns.")
            if len(ipd) > 100_000:
                raise ValueError("Limit this interactive fit to 100,000 rows.")
            entry_values = ipd["entry_years"].to_numpy() if "entry_years" in ipd.columns else None
            if st.button("Fit censored-IPD survival models", key="psm_fit_ipd"):
                fits = compare_ipd_survival_models(
                    ipd["follow_up_years"].to_numpy(), ipd["event"].to_numpy(),
                    entry_times=entry_values,
                )
                st.session_state["psm_ipd_fits"] = fits
        except (ValueError, KeyError, pd.errors.ParserError) as exc:
            st.error(f"IPD validation failed: {exc}")
    ipd_fits = st.session_state.get("psm_ipd_fits")
    if ipd_fits:
        fit_table = pd.DataFrame([{
            "Family": fit.family, "Log likelihood": fit.log_likelihood,
            "AIC": fit.aic, "BIC": fit.bic, "Patients": fit.n,
            "Events": fit.events, "Parameters": str(fit.parameters),
        } for fit in ipd_fits])
        st.dataframe(fit_table, hide_index=True, use_container_width=True)
        st.caption("AIC/BIC compare in-sample likelihood fit; they do not establish clinical plausibility or validate long-term extrapolation.")
        selected_family = st.selectbox(
            "IPD fit to transfer", [fit.family for fit in ipd_fits],
            key="psm_ipd_transfer_family",
        )
        selected_fit = next(fit for fit in ipd_fits if fit.family == selected_family)
        if selected_fit.covariance_log_parameters is not None:
            try:
                draws = sample_fitted_parameters(selected_fit, draws=1000, seed=2026)
                st.write(f"Correlated log-parameter draws available for the {selected_fit.family} model.")
                st.dataframe(pd.DataFrame(draws, columns=selected_fit.parameter_names).describe().T,
                             use_container_width=True)
            except ValueError as exc:
                st.warning(str(exc))
        if selected_fit.convergence_warning:
            st.warning(selected_fit.convergence_warning)
        st.warning(
            "Observed-information intervals are asymptotic and conditional on the selected family. "
            "They do not establish external validity or transportability to another trial population."
        )
        if selected_fit.covariance_log_parameters is not None:
            transfer_target = st.selectbox(
                "Apply this IPD fit to structural curve",
                ["treatment_os", "treatment_pfs", "comparator_os", "comparator_pfs"],
                format_func=lambda value: {
                    "treatment_os": "Intervention OS",
                    "treatment_pfs": "Intervention PFS",
                    "comparator_os": "Comparator OS",
                    "comparator_pfs": "Comparator PFS",
                }[value],
                key="psm_ipd_transfer_target",
            )
            if st.button("Transfer fitted curve + covariance to structural scenario",
                         key="psm_ipd_transfer_button"):
                try:
                    from ma.survival_validation import ipd_fit_to_scenario_curve
                    payload = ipd_fit_to_scenario_curve(selected_fit)
                    scenario_text = st.session_state.get("psm_structural_scenarios")
                    scenarios = json.loads(scenario_text) if scenario_text else [{
                        "label": "IPD-calibrated scenario", "weight": 1.0,
                        "treatment_os": {"family": treatment.os.family, "parameters": dict(treatment.os.parameters)},
                        "treatment_pfs": {"family": treatment.pfs.family, "parameters": dict(treatment.pfs.parameters)},
                        "comparator_os": {"family": comparator.os.family, "parameters": dict(comparator.os.parameters)},
                        "comparator_pfs": {"family": comparator.pfs.family, "parameters": dict(comparator.pfs.parameters)},
                    }]
                    if not isinstance(scenarios, list) or not scenarios:
                        raise ValueError("Structural scenarios must be a non-empty JSON array.")
                    scenario_index = 0
                    scenarios[scenario_index][transfer_target] = payload["curve"]
                    covariance = scenarios[scenario_index].setdefault("parameter_covariance", {})
                    covariance[transfer_target] = payload["parameter_covariance"]
                    st.session_state["psm_structural_scenarios"] = json.dumps(scenarios, indent=2)
                    st.session_state["psm_ipd_transfer_audit"] = {
                        "target": transfer_target, "family": selected_fit.family,
                        "n": selected_fit.n, "events": selected_fit.events,
                        "aic": selected_fit.aic, "bic": selected_fit.bic,
                        "covariance_scale": payload["covariance_scale"],
                    }
                    st.success(
                        f"Transferred {selected_fit.family} fit ({selected_fit.n} patients, "
                        f"{selected_fit.events} events) to the first structural scenario. "
                        "Review the updated JSON before running joint uncertainty."
                    )
                except (ValueError, TypeError, json.JSONDecodeError) as exc:
                    st.error(f"Could not transfer IPD fit: {exc}")
        else:
            st.info("This fit has no estimable observed-information covariance and cannot be transferred into joint PSA.")
        audit = st.session_state.get("psm_ipd_transfer_audit")
        if audit:
            st.caption(
                f"Last transfer: {audit['target']} · {audit['family']} · "
                f"n={audit['n']}, events={audit['events']} · AIC {audit['aic']:.2f}, "
                f"BIC {audit['bic']:.2f} · covariance on {audit['covariance_scale']}."
            )

    st.markdown("---")
    section_title(4, "Model-family and structural uncertainty",
                  "Compare explicit alternative OS/PFS extrapolation structures and combine results using declared weights.")
    st.caption(
        "Enter plausible alternative curve structures for both arms. Scenario weights are explicit expert "
        "judgements and are normalised to one; they are not inferred from RMSE, AIC or BIC. Costs, utilities, "
        "time-on-treatment curves and pathway assumptions remain fixed at the base-case values."
    )
    def curve_spec(curve):
        return {"family": curve.family, "parameters": dict(curve.parameters)}
    default_scenarios = [{
        "label": "Current base-case structure", "weight": 1.0,
        "treatment_os": curve_spec(treatment.os),
        "treatment_pfs": curve_spec(treatment.pfs),
        "comparator_os": curve_spec(comparator.os),
        "comparator_pfs": curve_spec(comparator.pfs),
    }]
    raw_scenarios = st.text_area(
        "Structural scenarios (JSON array; add alternative families and weights)",
        value=json.dumps(default_scenarios, indent=2), height=300,
        key="psm_structural_scenarios",
    )
    if st.button("Run structural uncertainty analysis", key="psm_run_structural"):
        try:
            from ma.survival_structural import run_structural_uncertainty
            scenario_inputs = json.loads(raw_scenarios)
            structural = run_structural_uncertainty(
                treatment, comparator, scenario_inputs,
                horizon_years=int(horizon), cycles_per_year=int(cycles),
                discount_cost=disc_cost, discount_qaly=disc_qaly, threshold=threshold,
            )
            st.session_state["psm_structural_result"] = {
                "scenarios": [item.__dict__ for item in structural.scenarios],
                "weights": list(structural.normalized_weights),
                "expected_cost": structural.expected_incremental_cost,
                "expected_qaly": structural.expected_incremental_qaly,
                "expected_nmb": structural.expected_incremental_nmb,
                "probability": structural.probability_cost_effective,
                "nmb_interval": list(structural.incremental_nmb_interval),
            }
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            st.error(f"Structural analysis could not complete: {exc}")
    structural_result = st.session_state.get("psm_structural_result")
    if structural_result:
        st.write("**Weighted model-averaged outcomes**")
        weighted = st.columns(4)
        weighted[0].metric("Expected incremental cost", f"{structural_result['expected_cost']:,.0f}")
        weighted[1].metric("Expected incremental QALYs", f"{structural_result['expected_qaly']:.3f}")
        weighted[2].metric("Expected incremental NMB", f"{structural_result['expected_nmb']:,.0f}")
        weighted[3].metric("Weighted CE probability", f"{structural_result['probability']:.1%}")
        st.caption(
            "Weighted incremental NMB scenario interval: "
            f"{structural_result['nmb_interval'][0]:,.0f} to {structural_result['nmb_interval'][1]:,.0f}. "
            "This is a weighted scenario range, not a confidence or credible interval."
        )
        detail = pd.DataFrame(structural_result["scenarios"])
        detail["normalised_weight"] = structural_result["weights"]
        st.dataframe(detail, hide_index=True, use_container_width=True)
        st.warning(
            "Model averaging is only as credible as the candidate structures and weights supplied. "
            "Do not interpret subjective weights as posterior model probabilities. Assess clinical "
            "plausibility, external validation and tail behaviour before decision use."
        )


    st.markdown("---")
    section_title(5, "Joint parameter and structural uncertainty",
                  "Combine scenario-weighted model-family uncertainty with correlated survival-parameter draws.")
    st.caption(
        "This nested analysis uses the structural scenario JSON above. Add an optional "
        "'parameter_covariance' object to each scenario to propagate within-curve uncertainty. "
        "Matrices are covariance on log parameters: exponential [rate], Weibull [scale, shape]. "
        "Curves without a matrix remain fixed."
    )
    joint_controls = st.columns(2)
    joint_draws = joint_controls[0].select_slider(
        "Draws per structural scenario", [100, 250, 500, 1000, 2000], value=250,
        key="psm_joint_draws",
    )
    joint_seed = joint_controls[1].number_input(
        "Joint PSA seed", 0, 4_294_967_295, 20261212, step=1,
        key="psm_joint_seed",
    )
    if st.button("Run joint parameter + structural analysis", key="psm_run_joint"):
        try:
            from ma.survival_structural_joint import run_joint_survival_uncertainty
            joint = run_joint_survival_uncertainty(
                treatment, comparator, json.loads(raw_scenarios),
                draws_per_scenario=int(joint_draws), seed=int(joint_seed),
                horizon_years=int(horizon), cycles_per_year=int(cycles),
                discount_cost=disc_cost, discount_qaly=disc_qaly, threshold=threshold,
            )
            st.session_state["psm_joint_result"] = {
                "scenarios": [item.__dict__ for item in joint.scenarios],
                "expected_cost": joint.expected_incremental_cost,
                "expected_qaly": joint.expected_incremental_qaly,
                "expected_nmb": joint.expected_incremental_nmb,
                "probability": joint.probability_cost_effective,
                "interval": list(joint.incremental_nmb_interval),
                "accepted": joint.total_accepted_draws,
                "rejected": joint.total_rejected_draws,
                "seed": int(joint_seed),
            }
        except (ValueError, TypeError, json.JSONDecodeError, np.linalg.LinAlgError) as exc:
            st.error(f"Joint uncertainty analysis could not complete: {exc}")
    joint_result = st.session_state.get("psm_joint_result")
    if joint_result:
        metrics = st.columns(4)
        metrics[0].metric("Weighted incremental cost", f"{joint_result['expected_cost']:,.0f}")
        metrics[1].metric("Weighted incremental QALYs", f"{joint_result['expected_qaly']:.3f}")
        metrics[2].metric("Weighted incremental NMB", f"{joint_result['expected_nmb']:,.0f}")
        metrics[3].metric("Probability cost-effective", f"{joint_result['probability']:.1%}")
        st.caption(
            f"Weighted 95% simulation interval for incremental NMB: "
            f"{joint_result['interval'][0]:,.0f} to {joint_result['interval'][1]:,.0f}. "
            f"{joint_result['accepted']:,} accepted draws; {joint_result['rejected']:,} rejected "
            f"for PFS/OS incoherence; seed {joint_result['seed']}."
        )
        st.dataframe(pd.DataFrame(joint_result["scenarios"]), hide_index=True,
                     use_container_width=True)
        st.warning(
            "Outer weights are user judgements, not posterior probabilities. Covariance is only "
            "within each individual curve; cross-curve, cross-arm and non-survival parameter "
            "correlation are not represented. Simulation percentiles are conditional on the "
            "entered assumptions and are not automatically calibrated credible intervals."
        )
