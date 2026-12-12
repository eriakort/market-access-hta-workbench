"""Interactive multi-state cohort economic model workbench."""
import json
import numpy as np
import pandas as pd
import streamlit as st

from ma.multistate import run_multistate_model, run_multistate_psa, run_multistate_empirical_psa
from ma.multistate_estimation import estimate_transition_intensities
from ma.multistate_bootstrap import bootstrap_transition_intensities
from ma.multistate_regression import fit_transition_intensity_regression
from ma.ui import page_header, section_title


def _csv_numbers(raw, label):
    try:
        values = [float(x.strip()) for x in raw.split(",")]
    except ValueError as exc:
        raise ValueError(f"{label} must be comma-separated numbers.") from exc
    if not values:
        raise ValueError(f"{label} cannot be empty.")
    return values


def render():
    page_header(
        "Multi-state economic model",
        "Model complex disease pathways with transparent transition dynamics",
        "Define health states, transition intensities, state rewards and one-off transition costs. "
        "The engine uses a continuous-time generator and uniformization to derive cycle probabilities.",
    )
    with st.expander("Estimate transition intensities from observed IPD", expanded=False):
        st.write(
            "Upload one row per at-risk spell, ending at the first transition out of the origin state or censoring. "
            "The estimator fits constant cause-specific intensities and produces a generator matrix for review."
        )
        uploaded = st.file_uploader(
            "De-identified multi-state spell data (CSV)",
            type=["csv"], key="multistate_ipd_upload",
        )
        estimate_states = st.text_input(
            "State list for estimation (comma-separated)",
            "Stable, Progressed, Dead", key="multistate_estimation_states",
        )
        confidence = st.selectbox("Transition interval confidence level", [0.90, 0.95, 0.99], index=1,
                                  key="multistate_estimation_confidence")
        if uploaded is not None:
            try:
                if uploaded.size > 2 * 1024 * 1024:
                    raise ValueError("CSV upload must not exceed 2 MB.")
                ipd = pd.read_csv(uploaded)
                if len(ipd) > 100000:
                    raise ValueError("CSV must contain no more than 100,000 at-risk spells.")
                state_names = [x.strip() for x in estimate_states.split(",")]
                fit = estimate_transition_intensities(ipd, states=state_names, confidence_level=float(confidence))
                st.success(
                    f"Estimated {fit.n_events:,} transitions across {fit.n_spells:,} spells "
                    f"({fit.total_person_years:,.2f} person-years)."
                )
                st.dataframe(fit.table, hide_index=True, use_container_width=True)
                st.code(json.dumps(fit.generator.tolist(), indent=2), language="json")
                st.download_button(
                    "Download estimated generator matrix",
                    data=json.dumps({"states": list(fit.states), "generator": fit.generator.tolist(),
                                     "log_likelihood": fit.log_likelihood}, indent=2),
                    file_name="estimated_transition_generator.json",
                    mime="application/json",
                )
                for warning in fit.warnings:
                    st.warning(warning)
                if st.checkbox("Quantify uncertainty with patient-level cluster bootstrap",
                               key="multistate_patient_bootstrap_enabled"):
                    boot_draws = st.number_input("Patient-bootstrap draws", min_value=100,
                                                  max_value=5000, value=1000, step=100,
                                                  key="multistate_patient_bootstrap_draws")
                    boot_seed = st.number_input("Bootstrap seed", min_value=0,
                                                max_value=2147483647, value=2026, step=1,
                                                key="multistate_patient_bootstrap_seed")
                    if st.button("Run patient-level transition bootstrap",
                                 key="run_multistate_patient_bootstrap"):
                        bootstrap = bootstrap_transition_intensities(
                            ipd, states=state_names, simulations=int(boot_draws),
                            seed=int(boot_seed), confidence_level=float(confidence),
                        )
                        st.success(
                            f"Accepted {bootstrap.accepted_draws:,} bootstrap draws "
                            f"from {bootstrap.unique_patients:,} unique patients."
                        )
                        st.dataframe(bootstrap.interval_table, hide_index=True,
                                     use_container_width=True)
                        st.download_button(
                            "Download bootstrap generator draws and covariance",
                            data=json.dumps({
                                "states": list(bootstrap.states),
                                "point_generator": bootstrap.point_generator.tolist(),
                                "generator_draws": bootstrap.generator_draws.tolist(),
                                "covariance_off_diagonal": bootstrap.covariance_off_diagonal.tolist(),
                                "off_diagonal_order": [
                                    [bootstrap.states[i], bootstrap.states[j]]
                                    for i in range(len(bootstrap.states))
                                    for j in range(len(bootstrap.states)) if i != j
                                ],
                                "seed": bootstrap.seed,
                                "accepted_draws": bootstrap.accepted_draws,
                            }, indent=2),
                            file_name="patient_bootstrap_transition_generators.json",
                            mime="application/json",
                        )
                        for warning in bootstrap.warnings:
                            st.warning(warning)
                st.markdown("**Covariate-adjusted transition regression**")
                st.caption(
                    "Fit transition-specific exponential proportional-intensity models with numeric covariates. "
                    "Categorical variables must be encoded as indicator columns before upload."
                )
                covariate_raw = st.text_input(
                    "Numeric covariate columns (comma-separated)",
                    "", key="multistate_regression_covariates"
                )
                if st.button("Fit covariate-adjusted transition models",
                             key="run_multistate_covariate_regression"):
                    try:
                        covariates = [x.strip() for x in covariate_raw.split(",") if x.strip()]
                        regression = fit_transition_intensity_regression(
                            ipd, covariates, states=state_names
                        )
                        st.success(
                            f"Fitted transition-specific models across {regression.n_spells:,} spells "
                            f"from {regression.n_patients:,} patients."
                        )
                        st.dataframe(regression.coefficients, hide_index=True,
                                     use_container_width=True)
                        st.code(json.dumps({
                            "states": list(regression.states),
                            "generator_at_mean_covariates": regression.generator_at_reference.tolist(),
                            "covariate_reference_values": regression.reference_values,
                            "log_likelihood": regression.log_likelihood,
                        }, indent=2), language="json")
                        st.download_button(
                            "Download covariate-adjusted generator",
                            data=json.dumps({
                                "states": list(regression.states),
                                "generator": regression.generator_at_reference.tolist(),
                                "reference_values": regression.reference_values,
                                "coefficients": regression.coefficients.replace(
                                    {np.nan: None}
                                ).to_dict(orient="records"),
                                "log_likelihood": regression.log_likelihood,
                            }, indent=2),
                            file_name="covariate_adjusted_transition_model.json",
                            mime="application/json",
                        )
                        for warning in regression.warnings:
                            st.warning(warning)
                    except (ValueError, TypeError, np.linalg.LinAlgError) as exc:
                        st.error(f"Covariate-adjusted regression could not run: {exc}")
            except (ValueError, TypeError, pd.errors.ParserError) as exc:
                st.error(f"Transition estimation could not run: {exc}")

    section_title(1, "Disease states and transition intensities")
    states_raw = st.text_input("State names (comma-separated)", "Stable, Progressed, Dead")
    try:
        states = [x.strip() for x in states_raw.split(",")]
        if len(states) < 2 or any(not x for x in states) or len(set(states)) != len(states):
            raise ValueError("Enter at least two unique, non-empty state names.")
        n = len(states)
        default_q = np.zeros((n, n))
        if n == 3 and states == ["Stable", "Progressed", "Dead"]:
            default_q = np.array([[-0.18, 0.15, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]])
        raw_q = st.text_area("Generator matrix Q (JSON; off-diagonal intensities per year)",
                             json.dumps(default_q.tolist(), indent=2), height=180)
        q = np.asarray(json.loads(raw_q), dtype=float)
        if q.shape != (n, n):
            raise ValueError("Generator matrix dimensions must match the number of states.")
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        st.error(str(exc))
        return

    section_title(2, "Initial cohort and health-state rewards")
    defaults = {
        "initial": "1, 0, 0" if n == 3 else ", ".join(["1"] + ["0"] * (n - 1)),
        "costs": "1200, 4200, 0" if n == 3 else ", ".join(["1000"] * n),
        "utilities": "0.9, 0.55, 0" if n == 3 else ", ".join(["0.8"] * n),
    }
    c1, c2, c3 = st.columns(3)
    initial_raw = c1.text_input("Initial state shares", defaults["initial"])
    costs_raw = c2.text_input("Annual state costs", defaults["costs"])
    utilities_raw = c3.text_input("State utilities (0–1)", defaults["utilities"])
    transition_raw = st.text_area(
        "Optional one-off transition-cost matrix (JSON; use zeros if not needed)",
        json.dumps(np.zeros((n, n)).tolist()), height=140,
    )

    section_title(3, "Time horizon and discounting")
    a, b, c = st.columns(3)
    horizon = a.number_input("Horizon (years)", min_value=0.1, max_value=100.0, value=10.0, step=1.0)
    cycle = b.selectbox("Cycle length", [1/12, 0.25, 0.5, 1.0], format_func=lambda x: {1/12: "Monthly", 0.25: "Quarterly", 0.5: "Six-monthly", 1.0: "Annual"}[x])
    discount = c.number_input("Annual discount rate (%)", min_value=0.0, max_value=20.0, value=3.5, step=0.5) / 100

    section_title(4, "Comparative parameter uncertainty")
    run_psa = st.checkbox("Run comparative PSA on transition intensities", value=False)
    if run_psa:
        default_comparator = q.copy()
        if n == 3 and states == ["Stable", "Progressed", "Dead"] and np.allclose(q, [[-0.18, 0.15, 0.03], [0, -0.22, 0.22], [0, 0, 0]]):
            default_comparator = np.array([[-0.21, 0.18, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]])
        default_cv = np.where(q > 0, 0.15, 0.0)
        default_comparator_cv = np.where(default_comparator > 0, 0.15, 0.0)
        comparator_raw = st.text_area("Comparator generator matrix Q (JSON)", json.dumps(default_comparator.tolist(), indent=2), height=160)
        cv1, cv2 = st.columns(2)
        treatment_cv_raw = cv1.text_area("Treatment transition-intensity CV matrix (JSON)", json.dumps(default_cv.tolist()), height=140)
        comparator_cv_raw = cv2.text_area("Comparator transition-intensity CV matrix (JSON)", json.dumps(default_comparator_cv.tolist()), height=140)
        p1, p2, p3 = st.columns(3)
        psa_draws = p1.number_input("PSA simulations", min_value=100, max_value=10000, value=1000, step=100)
        wtp = p2.number_input("Willingness to pay per QALY", min_value=0.0, value=30000.0, step=5000.0)
        psa_seed = p3.number_input("Random seed", min_value=0, max_value=2147483647, value=2026, step=1)

    st.markdown("**Empirical patient-bootstrap PSA**")
    st.caption(
        "Upload the JSON exports from patient-level bootstrap estimation for both arms. "
        "This uses the empirical joint transition-intensity draws rather than independent lognormal CV assumptions."
    )
    emp1, emp2 = st.columns(2)
    treatment_bootstrap_file = emp1.file_uploader(
        "Treatment-arm bootstrap generator JSON", type=["json"], key="multistate_empirical_treatment_upload"
    )
    comparator_bootstrap_file = emp2.file_uploader(
        "Comparator-arm bootstrap generator JSON", type=["json"], key="multistate_empirical_comparator_upload"
    )
    empirical_draws = st.number_input(
        "Empirical PSA simulations", min_value=100, max_value=10000, value=1000, step=100,
        key="multistate_empirical_psa_draws"
    )
    empirical_seed = st.number_input(
        "Empirical PSA seed", min_value=0, max_value=2147483647, value=2026, step=1,
        key="multistate_empirical_psa_seed"
    )

    if st.button("Run multi-state model", type="primary"):
        try:
            result = run_multistate_model(
                states, q, _csv_numbers(initial_raw, "Initial shares"),
                _csv_numbers(costs_raw, "State costs"),
                _csv_numbers(utilities_raw, "State utilities"),
                transition_costs=np.asarray(json.loads(transition_raw), dtype=float),
                horizon_years=float(horizon), cycle_years=float(cycle),
                cost_discount_rate=float(discount), utility_discount_rate=float(discount),
            )
            st.session_state["multistate_result"] = {
                "states": list(result.states), "times": result.times_years.tolist(),
                "occupancy": result.occupancy.tolist(), "state_years": result.state_years.tolist(),
                "cost": result.discounted_cost, "qalys": result.discounted_qalys,
                "undiscounted_cost": result.undiscounted_cost,
                "undiscounted_qalys": result.undiscounted_qalys,
                "transition_cost": result.transition_cost, "warnings": list(result.warnings),
            }
        except (ValueError, TypeError, ArithmeticError, json.JSONDecodeError) as exc:
            st.error(f"Model could not run: {exc}")

    saved = st.session_state.get("multistate_result")
    if not saved:
        return
    section_title(5, "Cohort and economic results")
    m1, m2, m3 = st.columns(3)
    m1.metric("Discounted costs", f"{saved['cost']:,.2f}")
    m2.metric("Discounted QALYs", f"{saved['qalys']:,.3f}")
    m3.metric("Transition costs (undiscounted)", f"{saved['transition_cost']:,.2f}")
    st.dataframe(pd.DataFrame({
        "State": saved["states"],
        "Accumulated state-years": saved["state_years"],
    }), hide_index=True, use_container_width=True)
    chart = pd.DataFrame(saved["occupancy"], columns=saved["states"])
    chart.insert(0, "Time (years)", saved["times"])
    st.line_chart(chart.set_index("Time (years)"))
    st.caption(
        f"Undiscounted costs: {saved['undiscounted_cost']:,.2f} · "
        f"Undiscounted QALYs: {saved['undiscounted_qalys']:,.3f}"
    )
    for warning in saved["warnings"]:
        st.warning(warning)

    if run_psa and st.button("Run comparative transition-intensity PSA", type="primary"):
        try:
            psa = run_multistate_psa(
                states, q, np.asarray(json.loads(comparator_raw), dtype=float),
                _csv_numbers(initial_raw, "Initial shares"),
                _csv_numbers(costs_raw, "State costs"),
                _csv_numbers(utilities_raw, "State utilities"),
                np.asarray(json.loads(transition_raw), dtype=float), None,
                treatment_intensity_cv=np.asarray(json.loads(treatment_cv_raw), dtype=float),
                comparator_intensity_cv=np.asarray(json.loads(comparator_cv_raw), dtype=float),
                horizon_years=float(horizon), cycle_years=float(cycle),
                cost_discount_rate=float(discount), utility_discount_rate=float(discount),
                willingness_to_pay=float(wtp), simulations=int(psa_draws), seed=int(psa_seed),
            )
            st.session_state["multistate_psa"] = {
                "incremental_cost": psa.incremental_cost.tolist(),
                "incremental_qalys": psa.incremental_qalys.tolist(),
                "incremental_nmb": psa.incremental_nmb.tolist(),
                "probability": psa.probability_cost_effective,
                "cost_interval": list(psa.cost_interval),
                "qaly_interval": list(psa.qaly_interval),
                "nmb_interval": list(psa.nmb_interval),
                "simulations": psa.simulations, "seed": psa.seed, "wtp": psa.willingness_to_pay,
            }
        except (ValueError, TypeError, ArithmeticError, json.JSONDecodeError) as exc:
            st.error(f"PSA could not run: {exc}")

    psa_saved = st.session_state.get("multistate_psa") if run_psa else None
    if psa_saved:
        section_title(6, "Comparative PSA results")
        st.caption(
            f"{psa_saved['simulations']:,} simulations · seed {psa_saved['seed']} · "
            f"WTP {psa_saved['wtp']:,.0f} per QALY"
        )
        x1, x2, x3 = st.columns(3)
        x1.metric("Probability cost-effective", f"{psa_saved['probability']:.1%}")
        x2.metric("Incremental cost 95% simulation interval",
                  f"{psa_saved['cost_interval'][0]:,.0f} to {psa_saved['cost_interval'][1]:,.0f}")
        x3.metric("Incremental QALY 95% simulation interval",
                  f"{psa_saved['qaly_interval'][0]:.3f} to {psa_saved['qaly_interval'][1]:.3f}")
        st.metric("Incremental NMB 95% simulation interval",
                  f"{psa_saved['nmb_interval'][0]:,.0f} to {psa_saved['nmb_interval'][1]:,.0f}")
        st.scatter_chart(pd.DataFrame({
            "Incremental costs": psa_saved["incremental_cost"],
            "Incremental QALYs": psa_saved["incremental_qalys"],
        }), x="Incremental QALYs", y="Incremental costs")
        st.warning(
            "Only transition intensities vary in this PSA. Positive off-diagonal intensities are sampled "
            "independently from moment-matched lognormal distributions; structural-zero transitions remain "
            "zero. State costs, utilities, transition costs and cross-transition correlations are fixed. "
            "This is parameter uncertainty conditional on the specified model structures, not structural uncertainty."
        )

    if treatment_bootstrap_file is not None and comparator_bootstrap_file is not None:
        if st.button("Run empirical patient-bootstrap economic PSA", type="primary",
                     key="run_multistate_empirical_psa"):
            try:
                if treatment_bootstrap_file.size > 2 * 1024 * 1024 or comparator_bootstrap_file.size > 2 * 1024 * 1024:
                    raise ValueError("Each bootstrap JSON upload must not exceed 2 MB.")
                treatment_payload = json.loads(treatment_bootstrap_file.getvalue().decode("utf-8"))
                comparator_payload = json.loads(comparator_bootstrap_file.getvalue().decode("utf-8"))
                if treatment_payload.get("states") != states or comparator_payload.get("states") != states:
                    raise ValueError("Both bootstrap exports must use exactly the current state names and order.")
                empirical = run_multistate_empirical_psa(
                    states,
                    np.asarray(treatment_payload["generator_draws"], dtype=float),
                    np.asarray(comparator_payload["generator_draws"], dtype=float),
                    _csv_numbers(initial_raw, "Initial shares"),
                    _csv_numbers(costs_raw, "State costs"),
                    _csv_numbers(utilities_raw, "State utilities"),
                    np.asarray(json.loads(transition_raw), dtype=float), None,
                    horizon_years=float(horizon), cycle_years=float(cycle),
                    cost_discount_rate=float(discount), utility_discount_rate=float(discount),
                    willingness_to_pay=float(wtp) if run_psa else 30000.0,
                    simulations=int(empirical_draws), seed=int(empirical_seed),
                )
                st.session_state["multistate_empirical_psa"] = {
                    "incremental_cost": empirical.incremental_cost.tolist(),
                    "incremental_qalys": empirical.incremental_qalys.tolist(),
                    "incremental_nmb": empirical.incremental_nmb.tolist(),
                    "probability": empirical.probability_cost_effective,
                    "cost_interval": list(empirical.cost_interval),
                    "qaly_interval": list(empirical.qaly_interval),
                    "nmb_interval": list(empirical.nmb_interval),
                    "simulations": empirical.simulations, "seed": empirical.seed,
                    "wtp": empirical.willingness_to_pay,
                    "treatment_source_draws": empirical.treatment_source_draws,
                    "comparator_source_draws": empirical.comparator_source_draws,
                }
            except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError,
                    ArithmeticError) as exc:
                st.error(f"Empirical bootstrap PSA could not run: {exc}")

    empirical_saved = st.session_state.get("multistate_empirical_psa")
    if empirical_saved:
        section_title(7, "Empirical patient-bootstrap economic PSA")
        st.caption(
            f"{empirical_saved['simulations']:,} economic simulations · seed {empirical_saved['seed']} · "
            f"{empirical_saved['treatment_source_draws']:,} treatment and "
            f"{empirical_saved['comparator_source_draws']:,} comparator source draws"
        )
        e1, e2, e3 = st.columns(3)
        e1.metric("Probability cost-effective", f"{empirical_saved['probability']:.1%}")
        e2.metric("Incremental cost 95% simulation interval",
                  f"{empirical_saved['cost_interval'][0]:,.0f} to {empirical_saved['cost_interval'][1]:,.0f}")
        e3.metric("Incremental QALY 95% simulation interval",
                  f"{empirical_saved['qaly_interval'][0]:.3f} to {empirical_saved['qaly_interval'][1]:.3f}")
        st.metric("Incremental NMB 95% simulation interval",
                  f"{empirical_saved['nmb_interval'][0]:,.0f} to {empirical_saved['nmb_interval'][1]:,.0f}")
        st.scatter_chart(pd.DataFrame({
            "Incremental costs": empirical_saved["incremental_cost"],
            "Incremental QALYs": empirical_saved["incremental_qalys"],
        }), x="Incremental QALYs", y="Incremental costs")
        st.warning(
            "The economic PSA resamples empirical patient-bootstrap generator matrices independently "
            "within treatment and comparator arms. This preserves within-arm dependence among transition "
            "intensities represented in the empirical draws, but does not model cross-arm pairing or "
            "uncertainty in costs, utilities, transition costs, initial shares or discount rates. "
            "Results remain conditional on the fitted constant-intensity cohort model and source populations."
        )
